export interface Item { id: number; name: string; tags: string[]; location: number; description: string; uses?: number; charges?: number }
export interface Container { id: number; name: string; slots: number }
export interface Character {
  name: string; url_name: string; background: string; description: string; traits: string; bonds: string;
  scars: string; omens: string; portrait: string; gold: number; notes: string;
  items: Item[]; containers: Container[];
  party?: { name: string; url: string; description: string };
  [stat: string]: unknown;
}

export async function getCharacter(user: string, slug: string): Promise<Character> {
  const res = await fetch(`/api/users/${user}/characters/${slug}/`, { credentials: 'same-origin' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = await res.json();
  // The API sends items and containers as JSON strings inside the JSON (as the database stores them).
  for (const key of ['items', 'containers']) if (typeof data[key] === 'string') data[key] = JSON.parse(data[key]);
  return data;
}
