// Experiment A: bundle Kettlewright's existing ES modules with Bun, no source changes.
// bun run experiments/bun-frontend/bun-build.ts [repo]   -> <repo>/app/static/dist/bun/{...hashed files, manifest.json}
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';

const repo = process.argv[2] ?? join(import.meta.dir, '../..');
const staticDir = join(repo, 'app/static');
const outdir = join(staticDir, 'dist/bun');
const entries = readFileSync(join(import.meta.dir, 'entries.txt'), 'utf8').split('\n').filter(Boolean);

// Classic scripts (globals, no import/export) stay out of the ESM bundle: wrapping them would hide their globals.
const classic = new Set([
  'src/js/main.js', 'src/js/csrf.js', 'src/js/companions.js', 'src/js/parties.js',
  'src/js/maps/board_theme.js', 'src/js/activity/board.js',
]);
const modules = entries.filter((e) => !classic.has(e) && Bun.file(join(staticDir, e)).size > 0);
const missing = entries.filter((e) => !classic.has(e) && Bun.file(join(staticDir, e)).size === 0);

rmSync(outdir, { recursive: true, force: true });
const t0 = performance.now();
const result = await Bun.build({
  entrypoints: modules.map((e) => join(staticDir, e)),
  root: join(staticDir, 'src/js'),
  outdir,
  format: 'esm',
  target: 'browser',
  splitting: true,
  minify: true,
  sourcemap: 'linked',
  naming: { entry: '[dir]/[name]-[hash].[ext]', chunk: 'chunks/[name]-[hash].[ext]', asset: 'assets/[name]-[hash].[ext]' },
  // Remote modules (Alpine from jsDelivr, the Activity's vendored SDK, Excalidraw via the import map) stay remote.
  external: ['https://*', '/activity/*', 'excalidraw', 'react', 'react-dom', 'react-dom/client', 'react/jsx-runtime', 'preact', '#kettlewright'],
});
const t1 = performance.now();
if (!result.success) {
  for (const log of result.logs) console.error(log);
  process.exit(1);
}

// manifest: src path (as templates name it) -> dist path
const manifest: Record<string, string> = {};
let total = 0;
let entryCount = 0;
let chunkCount = 0;
for (const out of result.outputs) {
  if (out.kind === 'sourcemap') continue;
  total += out.size;
  if (out.kind === 'entry-point') {
    entryCount++;
    const rel = relative(staticDir, out.path);
    // dist/bun/maps/shared_map-abc123.js -> src/js/maps/shared_map.js
    const src = 'src/js/' + relative(outdir, out.path).replace(/-[a-z0-9]+\.js$/, '.js');
    manifest[src] = rel;
  } else if (out.kind === 'chunk') chunkCount++;
}
writeFileSync(join(outdir, 'manifest.json'), JSON.stringify(manifest, null, 1));
console.log(`built ${modules.length} module entries in ${(t1 - t0).toFixed(0)} ms: ${entryCount} entries + ${chunkCount} shared chunks, ${(total / 1024).toFixed(0)} KB minified`);
if (missing.length) console.log('referenced by templates but missing:', missing.join(', '));
