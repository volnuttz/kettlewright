// Flask-Babel's catalogs, compiled to JSON by po2json.ts (one file per language, fetched once).
let catalog: Record<string, string> = {};

export async function loadLocale(lang: string): Promise<void> {
  if (lang === 'en') return;
  const res = await fetch(`/i18n/${lang}.json`);
  if (res.ok) catalog = await res.json();
}

// gettext with Babel-style %(name)s placeholders.
export function t(msgid: string, vars: Record<string, string | number> = {}): string {
  const text = catalog[msgid] || msgid;
  return text.replace(/%\((\w+)\)s/g, (_, k) => String(vars[k] ?? ''));
}
