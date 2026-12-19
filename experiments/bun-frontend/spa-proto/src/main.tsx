// The site's stylesheet, compiled from the same SCSS with dart-sass (bun-build step), bundled by Bun.
import './site.css';
import { render } from 'preact';
import { signal } from '@preact/signals';
import { getCharacter, type Character } from './api';
import { CharacterSheet } from './CharacterSheet';
import { loadLocale, t } from './i18n';

const state = signal<{ c?: Character; error?: string }>({});

function App() {
  const { c, error } = state.value;
  if (error) return <p class="body-container">{t('Error')}: {error}</p>;
  if (!c) return <p class="body-container">{t('Loading…')}</p>;
  return <div class="body-container"><CharacterSheet c={c} /></div>;
}

// /spa/users/<user>/characters/<slug>/
const [, , , user, , slug] = location.pathname.split('/');
const lang = new URLSearchParams(location.search).get('lang') ?? 'en';
render(<App />, document.getElementById('app')!);
loadLocale(lang)
  .then(() => getCharacter(user, slug))
  .then((c) => (state.value = { c }))
  .catch((e) => (state.value = { error: String(e) }));
