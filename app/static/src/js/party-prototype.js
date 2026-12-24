// PROTOTYPE (templates/main/prototype): the variant switcher, menus, and who is hurt. Throwaway.
const switcher = document.getElementById('pp-switcher');
const variants = ['a', 'b', 'c'];
function step(by) {
  const url = new URL(location.href);
  url.searchParams.set('variant', variants[(variants.indexOf(switcher.dataset.variant) + by + 3) % 3]);
  location.replace(url);
}
switcher.addEventListener('click', (event) => {
  const by = event.target.closest('[data-step]')?.dataset.step;
  if (by) step(Number(by));
});
document.addEventListener('keydown', (event) => {
  if (event.target.closest('input, textarea, select, [contenteditable], [role="tab"]')) return;
  if (event.key === 'ArrowLeft') step(-1);
  if (event.key === 'ArrowRight') step(1);
});

// A real version renders this on the server: HP as a share of its maximum, and who is hurt or down.
const members = document.getElementById('party-members-content');
function markHealth() {
  members.querySelectorAll('.party-member').forEach((member) => {
    const stat = member.querySelector('.party-member-stat');
    const input = stat?.querySelector('input[type=number]');
    const [, now, max] = input ? [0, input.value, input.max] : stat?.textContent.match(/(\d+)\s*\/\s*(\d+)/) || [];
    if (!Number(max)) return;
    const health = Number(now) === 0 ? 'down' : Number(now) < Number(max) ? 'hurt' : 'ok';
    if (member.dataset.health !== health) member.dataset.health = health;
    member.style.setProperty('--hp', `${(100 * now) / max}%`);
  });
}
markHealth();
new MutationObserver(markHealth).observe(members, { childList: true });
members.addEventListener('input', markHealth);

// Today's rolls need only the time. (Runs after party_roll_history.js wrote the full date.)
const history = document.querySelector('.party-roll-entries');
function shortTimes() {
  history.querySelectorAll('time[datetime]').forEach((time) => {
    const at = new Date(time.dateTime);
    const today = at.toDateString() === new Date().toDateString();
    const text = today ? at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : at.toLocaleDateString();
    if (time.textContent !== text) time.textContent = text;
  });
}
if (history) {
  shortTimes();
  new MutationObserver(shortTimes).observe(history, { childList: true, subtree: true });
}

// B and C put the day's parts on their own lines: no dots between them.
document.querySelectorAll('.pp-b .party-cal-part, .pp-c .party-cal-part').forEach((part) => {
  part.firstChild.textContent = part.firstChild.textContent.replace('·', '').trimStart();
});

// Where the party is, remembered on this device.
document.querySelectorAll('[name="pp-place"]').forEach((radio) => {
  const key = `pp-place-${document.getElementById('party-members').dataset.partyId}`;
  if (localStorage.getItem(key) === radio.value) radio.checked = true;
  radio.addEventListener('change', () => localStorage.setItem(key, radio.value));
});

// The ⋯ menu closes on a choice or a click elsewhere.
document.addEventListener('click', (event) => {
  document.querySelectorAll('.pp-menu[open]').forEach((menu) => {
    if (!event.target.closest('.pp-menu summary')) menu.open = false;
  });
});

// C on phones: the bottom bar drives the real tabs; More opens the whole list.
const more = document.getElementById('pp-more');
if (more) {
  const nav = document.getElementById('pp-nav');
  const setMore = (open) => {
    nav.classList.toggle('is-open', open);
    more.setAttribute('aria-expanded', String(open));
  };
  const sync = () => {
    const current = document.querySelector('#party-tabs [aria-selected="true"]')?.id;
    document.querySelectorAll('[data-pp-tab]').forEach((button) => {
      button.toggleAttribute('data-current', button.dataset.ppTab === current);
    });
  };
  more.addEventListener('click', () => setMore(!nav.classList.contains('is-open')));
  nav.addEventListener('click', (event) => {
    if (event.target.closest('.pp-item')) setMore(false);
  });
  document.querySelectorAll('[data-pp-tab]').forEach((button) => {
    button.addEventListener('click', () => {
      setMore(false);
      document.getElementById(button.dataset.ppTab).click();
      scrollTo({ top: 0 });
    });
  });
  new MutationObserver(sync).observe(document.getElementById('party-tabs'), {
    subtree: true,
    attributeFilter: ['aria-selected'],
  });
  sync();
}
