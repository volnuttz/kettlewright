// PROTOTYPE (templates/main/prototype): the HP bars, the place switch and the phone's bottom bar. Throwaway.

// An action's redirect lands on the plain address: keep saying which page this is.
const here = new URL(location.href);
if (!here.searchParams.has('variant')) {
  here.searchParams.set('variant', 'c');
  history.replaceState(history.state, '', here);
}

// A real version renders this on the server: HP as a share of its maximum.
const stage = document.querySelector('.pp-stage');
function fillBars() {
  stage.querySelectorAll('.party-member, .companion-card').forEach((card) => {
    const stat = card.querySelector('.party-member-stats, .companion-stats')?.firstElementChild;
    const input = stat?.querySelector('input[type=number]');
    const [, now, max] = input ? [0, input.value, input.max] : stat?.textContent.match(/(\d+)\s*\/\s*(\d+)/) || [];
    if (Number(max)) card.style.setProperty('--hp', `${(100 * now) / max}%`);
  });
}
fillBars();
stage
  .querySelectorAll('#party-members-content, #party-hirelings-content, #party-monsters')
  .forEach((list) => new MutationObserver(fillBars).observe(list, { childList: true, subtree: true }));
stage.addEventListener('input', fillBars);

// Today's rolls need only the time. (Runs after party_roll_history.js wrote the full date.)
const rolls = document.querySelector('.party-roll-entries');
function shortTimes() {
  rolls.querySelectorAll('time[datetime]').forEach((time) => {
    const at = new Date(time.dateTime);
    const today = at.toDateString() === new Date().toDateString();
    const text = today ? at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : at.toLocaleDateString();
    if (time.textContent !== text) time.textContent = text;
  });
}
if (rolls) {
  shortTimes();
  new MutationObserver(shortTimes).observe(rolls, { childList: true, subtree: true });
}

// The day's second line spaces the watch and the moon: no dots between them.
document.querySelectorAll('.party-watch, .party-moon-item').forEach((part) => {
  part.firstChild.textContent = '';
});

// Where the party is, remembered on this device.
document.querySelectorAll('[name="pp-place"]').forEach((radio) => {
  const key = `pp-place-${document.getElementById('party-members').dataset.partyId}`;
  if (localStorage.getItem(key) === radio.value) radio.checked = true;
  radio.addEventListener('change', () => localStorage.setItem(key, radio.value));
});

// The phone's Journal button repeats the count of new entries (party_journal.js writes it on the tab).
const fresh = document.querySelector('.journal-new');
const copy = document.querySelector('.pp-bottom-new');
if (fresh && copy) {
  const repeat = () => {
    copy.textContent = fresh.textContent;
    copy.hidden = fresh.hidden;
  };
  repeat();
  new MutationObserver(repeat).observe(fresh, { childList: true, attributes: true, attributeFilter: ['hidden'] });
}

// Manage party closes on a choice, Escape or a click elsewhere.
const manage = document.querySelector('.pp-manage');
document.addEventListener('click', (event) => {
  if (manage?.open && !event.target.closest('.pp-manage > summary')) manage.open = false;
});
document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || !manage?.open) return;
  manage.open = false;
  manage.querySelector('summary').focus();
});

// The list is vertical: up and down move along it too (party_view.js has left, right, Home and End).
const tabs = [...document.querySelectorAll('#party-tabs [role="tab"]')];
document.getElementById('party-tabs').addEventListener('keydown', (event) => {
  const by = { ArrowDown: 1, ArrowUp: -1 }[event.key];
  if (!by) return;
  event.preventDefault();
  const target = tabs[(tabs.indexOf(event.target.closest('[role="tab"]')) + by + tabs.length) % tabs.length];
  target.click();
  target.focus();
});

// Phones: the bottom bar drives the real tabs; More opens the whole list, and lights up for what is only there.
const more = document.getElementById('pp-more');
const nav = document.getElementById('pp-nav');
const shortcuts = document.querySelectorAll('[data-pp-tab]');
function setMore(open) {
  nav.classList.toggle('is-open', open);
  more.setAttribute('aria-expanded', String(open));
}
function sync() {
  const current = document.querySelector('#party-tabs [aria-selected="true"]')?.id;
  shortcuts.forEach((button) => button.toggleAttribute('data-current', button.dataset.ppTab === current));
  more.toggleAttribute('data-current', ![...shortcuts].some((button) => button.dataset.ppTab === current));
}
more.addEventListener('click', () => setMore(!nav.classList.contains('is-open')));
document.addEventListener('click', (event) => {
  if (event.target.closest('#pp-more, .pp-manage > summary')) return;
  if (event.target.closest('.pp-item') || !event.target.closest('#pp-nav')) setMore(false);
});
shortcuts.forEach((button) => {
  button.addEventListener('click', () => {
    document.getElementById(button.dataset.ppTab).click();
    scrollTo({ top: 0 });
  });
});
new MutationObserver(sync).observe(document.getElementById('party-tabs'), {
  subtree: true,
  attributeFilter: ['aria-selected'],
});
sync();
