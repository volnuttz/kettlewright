// PROTOTYPE (templates/main/prototype): the four party page ideas, driving the page's real forms. Throwaway.
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const page = $('.pc');
const engine = $('.pc-engine');

// ---- Flip between the ideas ----
const switcher = $('#pc-switcher');
function flip(by) {
  const url = new URL(location.href);
  url.searchParams.set('variant', String(((Number(switcher.dataset.variant) - 1 + by + 4) % 4) + 1));
  url.hash = '';
  location.replace(url);
}
document.addEventListener('keydown', (event) => {
  if (event.target.closest('input, textarea, select, dialog, .modal, [contenteditable]') || $('dialog[open]')) return;
  if (event.key === 'ArrowLeft') flip(-1);
  if (event.key === 'ArrowRight') flip(1);
});

// ---- Outdoors or underground: only that place's actions show ----
const placeKey = `pc-place-${page.dataset.party}`;
function setPlace(place) {
  page.dataset.at = place;
  localStorage.setItem(placeKey, place);
  $$('[name="pc-place"]').forEach((radio) => (radio.checked = radio.value === place));
}
setPlace(localStorage.getItem(placeKey) || 'outdoors');

// ---- Real forms, without leaving this design ----
async function send(form) {
  await fetch(form.getAttribute('action'), { method: 'POST', body: new FormData(form), redirect: 'manual' });
  history.replaceState(null, '', location.pathname + location.search);
  location.reload();
}
engine?.addEventListener('submit', (event) => {
  event.preventDefault();
  send(event.target);
});
// Who takes part is chosen by face.
$$('[name="participants"]').forEach((input) => {
  const face = $(`#person-${input.value} img`)?.cloneNode();
  if (face) input.after(face);
  input.closest('label').classList.add('is-person');
});
const forms = {
  watch: '.wilderness-watch',
  'event-outdoors': '.wilderness-actions:not(.dungeon-actions) .wilderness-event-bar',
  'event-underground': '.dungeon-actions .wilderness-event-bar',
};

// Read the page again and swap the parts marked data-live.
async function refresh() {
  const html = await (await fetch(location.href, { cache: 'no-store' })).text();
  const fresh = new DOMParser().parseFromString(html, 'text/html');
  $$('[data-live]').forEach((part) => {
    const next = $(`[data-live="${part.dataset.live}"]`, fresh);
    if (next) part.replaceWith(next);
  });
}
async function saveStat(id, stat, value) {
  const body = new URLSearchParams({ stat, value: String(value) });
  const response = await fetch(`/party/${page.dataset.party}/members/${id}/stat`, { method: 'POST', body });
  if (response.ok) await refresh();
}

function openDialog(id) {
  $$('dialog[open]').forEach((dialog) => dialog.close());
  document.getElementById(id)?.showModal();
}

document.addEventListener('click', (event) => {
  const hit = (name) => event.target.closest(`[data-${name}]`);
  const act = hit('act');
  if (hit('flip')) flip(Number(hit('flip').dataset.flip));
  else if (act?.dataset.act === 'dice') $('#warden-dice-button').click();
  else if (act) $(`[aria-controls="${act.dataset.act}-modal"]`, engine)?.click();
  else if (hit('send')) send($(forms[hit('send').dataset.send], engine));
  else if (hit('person')) openDialog(`person-${hit('person').dataset.person}`);
  else if (hit('drawer')) openDialog(`drawer-${hit('drawer').dataset.drawer}`);
  else if (hit('dialog')) openDialog(hit('dialog').dataset.dialog);
  else if (hit('close')) hit('close').closest('dialog').close();
  else if (hit('step')) {
    const box = hit('step').closest('[data-stat]');
    const value = Number($('strong', box).textContent) + Number(hit('step').dataset.step);
    if (value >= 0 && value <= Number(box.dataset.max)) saveStat(box.dataset.id, box.dataset.stat, value);
  } else if (hit('heart')) {
    // The last full heart empties itself; any other sets HP to it.
    const row = hit('heart').closest('[data-id]');
    const n = Number(hit('heart').dataset.heart);
    saveStat(row.dataset.id, 'hp', $$('.is-on', row).length === n ? n - 1 : n);
  }
});
document.addEventListener('change', (event) => {
  if (event.target.name === 'pc-place') setPlace(event.target.value);
});
// A click on a dialog's backdrop closes it.
$$('.pc-sheet, .pc-drawer').forEach((dialog) =>
  dialog.addEventListener('click', (event) => event.target === dialog && dialog.close()),
);

// A result the page already shows needs no notice as well.
const newest = $('.mp-last, .cd-last p') || $$('.ch-event').at(-1);
$$('.pc-toasts p').forEach((notice) => {
  const said = newest?.lastChild?.textContent.trim().slice(1, 60);
  notice.hidden = Boolean(said) && notice.textContent.includes(said);
});

// ---- 1 Map: drag to look round, choose a hex to go there ----
const world = $('.mp-world');
const svg = $('.mp-svg');
if (svg) {
  const view = svg.viewBox.baseVal;
  if (innerWidth < 700) {
    const middle = view.x + view.width / 2;
    view.width = 420;
    view.x = middle - 210;
  }
  const pick = $('.mp-pick');
  let from = null;
  let moved = false;
  svg.addEventListener('pointerdown', (event) => {
    from = { x: event.clientX, y: event.clientY, vx: view.x, vy: view.y };
    moved = false;
  });
  addEventListener('pointermove', (event) => {
    if (!from) return;
    const scale = Math.max(svg.clientWidth / view.width, svg.clientHeight / view.height);
    const [dx, dy] = [event.clientX - from.x, event.clientY - from.y];
    if (Math.hypot(dx, dy) > 5) moved = true;
    view.x = from.vx - dx / scale;
    view.y = from.vy - dy / scale;
  });
  addEventListener('pointerup', () => (from = null));
  const choose = (hex) => {
    $('.hx.is-picked')?.classList.remove('is-picked');
    const warden = !page.classList.contains('is-player');
    pick.hidden = !hex || 'here' in hex.dataset || (!warden && !hex.classList.contains('is-near'));
    if (pick.hidden) return;
    hex.classList.add('is-picked');
    hex.parentNode.insertBefore(hex, $('.mp-name, .mp-trail'));
    $('h2', pick).textContent = hex.dataset.name;
    $('p', pick).textContent = hex.classList.contains('is-near')
      ? 'Next to the party.'
      : 'Further off: it takes more than one watch.';
    const go = $('[data-go]', pick);
    go.textContent = warden ? 'Head here' : 'Go here';
    go.onclick = async () => {
      const body = new URLSearchParams({ [warden ? 'goal' : 'hex']: hex.dataset.hex });
      await fetch(world.dataset.travelUrl, { method: 'POST', body });
      if (warden) location.hash = 'travel'; // The Travel dialog opens with this hex as its destination.
      location.reload();
    };
  };
  svg.addEventListener('click', (event) => !moved && choose(event.target.closest('.hx')));
  svg.addEventListener('keydown', (event) => event.key === 'Enter' && choose(event.target.closest('.hx')));
}

// ---- 2 Conversation: newest at the bottom, Enter sends ----
const chat = $('.ch-write');
if (chat) {
  const down = () => {
    const box = $('.ch-feed');
    box.scrollTop = box.scrollHeight;
  };
  down();
  document.fonts?.ready.then(down);
  const words = $('textarea', chat);
  words.addEventListener('input', () => {
    words.style.height = 'auto';
    words.style.height = `${words.scrollHeight}px`;
  });
  words.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey) return;
    event.preventDefault();
    chat.requestSubmit();
  });
  chat.addEventListener('submit', async (event) => {
    event.preventDefault();
    const response = await fetch(chat.action, { method: 'POST', body: new FormData(chat) });
    if (!response.ok) return;
    words.value = '';
    await refresh();
    down();
  });
}
