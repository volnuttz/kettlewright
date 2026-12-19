// Experiment B: Bun in front of Flask. /static/* from disk (gzip kept in memory), the rest proxied to gunicorn.
// bun run bun-front.ts  (PORT=8200 UPSTREAM=http://127.0.0.1:8100 STATIC=app/static)
import { gzipSync } from 'bun';
import { join, normalize } from 'node:path';

const PORT = Number(process.env.PORT ?? 8200);
const UPSTREAM = process.env.UPSTREAM ?? 'http://127.0.0.1:8100';
const STATIC = process.env.STATIC ?? join(import.meta.dir, '../../app/static');
const gz = new Map<string, Uint8Array>();
const COMPRESSIBLE = /\.(js|mjs|css|json|svg|html|map)$/;

Bun.serve({
  port: PORT,
  async fetch(req) {
    const url = new URL(req.url);
    if (url.pathname.startsWith('/static/')) {
      const rel = normalize(decodeURIComponent(url.pathname.slice('/static/'.length)));
      if (rel.startsWith('..')) return new Response('bad path', { status: 400 });
      const path = join(STATIC, rel);
      const file = Bun.file(path);
      if (!(await file.exists())) return new Response('not found', { status: 404 });
      const headers: Record<string, string> = {
        'content-type': file.type,
        'cache-control': url.searchParams.has('v') || rel.startsWith('dist/bun/') ? 'public, max-age=31536000, immutable' : 'no-cache',
        etag: `"${file.size}-${file.lastModified}"`,
      };
      if (req.headers.get('if-none-match') === headers.etag) return new Response(null, { status: 304, headers });
      if (COMPRESSIBLE.test(rel) && (req.headers.get('accept-encoding') ?? '').includes('gzip')) {
        let body = gz.get(path);
        if (!body) gz.set(path, (body = gzipSync(new Uint8Array(await file.arrayBuffer()), { level: 9 })));
        return new Response(body, { headers: { ...headers, 'content-encoding': 'gzip', vary: 'accept-encoding' } });
      }
      return new Response(file, { headers });
    }
    // Everything else: Flask (pages, HTMX partials, JSON, Socket.IO long-polling).
    const target = UPSTREAM + url.pathname + url.search;
    const headers = new Headers(req.headers);
    headers.set('x-forwarded-for', this.requestIP(req)?.address ?? '');
    headers.set('x-forwarded-proto', url.protocol.replace(':', ''));
    return fetch(target, { method: req.method, headers, body: req.body, redirect: 'manual', decompress: false });
  },
});
console.log(`bun front on :${PORT} -> ${UPSTREAM}`);
