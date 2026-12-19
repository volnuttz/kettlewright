import { useMemo } from 'preact/hooks';
import type { Character, Item } from './api';
import { t } from './i18n';

// Cairn's sheet stats. The server pages take these from the game system (kettlewright.web); an SPA needs an API for it.
const STATS = [
  { key: 'hp', abbr: 'HP', id: 'hp' },
  { key: 'strength', abbr: 'STR', id: 'str' },
  { key: 'dexterity', abbr: 'DEX', id: 'dex' },
  { key: 'willpower', abbr: 'WIL', id: 'wil' },
];
const SECTIONS = ['omens', 'bonds', 'scars', 'notes', 'traits', 'description'] as const;
const SECTION_TITLES: Record<string, string> = {
  omens: 'Omens', bonds: 'Bonds', scars: 'Scars', notes: 'Notes', traits: 'Traits', description: 'Description',
};

function Stat({ c, s }: { c: Character; s: (typeof STATS)[number] }) {
  return (
    <div class="character-stat-card" id={`character-${s.id}-container`}>
      <div class="stat-card-heading"><h4>{t(s.abbr)}</h4></div>
      <p class="stat-readonly">{String(c[s.key])} <span>/ {String(c[s.key + '_max'])}</span></p>
    </div>
  );
}

function ItemRow({ item }: { item: Item }) {
  return (
    <div class="inventory-item-container">
      <div class="inventory-item-text">
        {item.name}
        {item.tags.length > 0 && <small> ({item.tags.join(', ')})</small>}
      </div>
    </div>
  );
}

export function CharacterSheet({ c }: { c: Character }) {
  const byContainer = useMemo(
    () => c.containers.map((box) => ({ box, items: c.items.filter((i) => i.location === box.id) })),
    [c],
  );
  return (
    <div class="sheet view-character-sheet">
      <div class="character-sheet-header">
        <div class="no-space" id="character-portrait-container">
          <img class="portrait" src={c.portrait} alt="" width={160} />
        </div>
        <div class="full-width row16spaced-top">
          <div>
            <h1>{c.name}</h1>
            <h2>{t(c.background)}</h2>
          </div>
        </div>
      </div>
      <div id="character-stats-container">
        <h3>{t('Stats')}</h3>
        <div class="stats-stats-container character-stat-dashboard">
          {STATS.map((s) => <Stat key={s.key} c={c} s={s} />)}
        </div>
      </div>
      <div class="sheet-layout">
        <div class="sheet-main">
          <div class="inventory-container character-sheet-inventory" id="inventory-container">
            <h3>{t('Inventory')} · {c.gold} {t('gold')}</h3>
            {byContainer.map(({ box, items }) => (
              <section key={box.id}>
                <h4 class="inventory-container-title subtitle">{t(box.name)} ({items.length}/{box.slots})</h4>
                {items.map((item) => <ItemRow key={item.id} item={item} />)}
              </section>
            ))}
          </div>
        </div>
        <aside class="sheet-side" aria-label={t('About the character')}>
          {SECTIONS.filter((k) => c[k]).map((k) => (
            <div key={k} id={`character-${k}-container`}>
              <h3>{t(SECTION_TITLES[k])}</h3>
              <p>{String(c[k])}</p>
            </div>
          ))}
          {c.party && (
            <div id="character-party-container">
              <h3>{t('Party')}</h3>
              <a href={`/${c.party.url}`}>{c.party.name}</a>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
