# PROTOTYPE: the party page with a sidebar (throwaway)

The party page in its own look, with a sidebar in place of the button row and the tabs: open it with `?variant=c`
(debug mode only). Without it the page is today's.

- Characters (with the hirelings and the shared gear), Actions and Monsters; then Journal, Jobs and Roll history: one
  section at a time.
- Wiki, World Map and Whiteboard open pages of their own, so they are boxes, not entries of the list; the Warden's Invite
  players (copies the join code) is a fourth.
- Backgrounds and Edit party are under Manage party.
- The party's picture is over its name and its description over Characters, on phones too; a party without them shows
  nothing in their place.
- Phones get a bottom bar: Characters, Actions, Journal and More (the whole list).

Run: `KW_SEED_PLAY=1 .claude/skills/kettlewright-dev/scripts/devsite.sh reset` (it recreates the dev database), log in
as warden or ann, open `/users/warden/parties/twin-lakes/?variant=c`. It reuses the page's real partials, so actions
really act. Files: this folder, `static/src/css/party-prototype.css`, `static/src/js/party-prototype.js`, and the switch
in `blueprints/party/page.py` (party_view). Tried and dropped, in this branch's history: three tabs, a table screen, and
four wholly new looks (map, conversation, story, cards).
