export {};
// Flask-Babel .po -> JSON {msgid: msgstr} for the browser. bun po2json.ts <messages.po> <out.json>
const [po, out] = process.argv.slice(2);
const text = await Bun.file(po).text();
const unq = (s: string) => JSON.parse(s);
const cat: Record<string, string> = {};
for (const block of text.split(/\n\s*\n/)) {
  if (/^#, .*fuzzy/m.test(block)) continue;
  const id = block.match(/^msgid ((?:".*"\n?)+)/m);
  const str = block.match(/^msgstr ((?:".*"\n?)+)/m);
  if (!id || !str) continue;
  const k = id[1].trim().split('\n').map(unq).join('');
  const v = str[1].trim().split('\n').map(unq).join('');
  if (k && v) cat[k] = v;
}
await Bun.write(out, JSON.stringify(cat));
console.log(`${Object.keys(cat).length} messages -> ${out}`);
