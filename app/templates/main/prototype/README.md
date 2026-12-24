# PROTOTYPE: party page redesign (throwaway)

Three variants of the party page on its own route, switchable with `?variant=a|b|c` (debug mode only) or the bar at the
bottom (← →). Without `?variant=` the page is today's.

- **A, Three tabs**: one column; Party / Play / World, one main button, the rest in a ⋯ menu.
- **B, Table screen**: no tabs; the roster and the scene on the left, the day, actions and rolls in a rail on the right.
- **C, Sidebar**: grouped navigation (Play / World / Manage), one section at a time; a bottom bar on phones.

Run: `KW_SEED_PLAY=1 .claude/skills/kettlewright-dev/scripts/devsite.sh reset`, log in as warden or ann, open
`/users/warden/parties/twin-lakes/?variant=a`. They reuse the page's real partials, so actions really act.
Files: this folder, `static/src/css/party-prototype.css`, `static/src/js/party-prototype.js`, and the switch in
`blueprints/party/page.py` (party_view).
