# PROTOTYPE: four ideas for the party page (throwaway)

Question: what if the party page were not a dashboard at all? On the real page, `?variant=1..4` (debug mode only; ← → flips):

1. **Map**: the world fills the screen, the party stands on it, actions sit in a dock.
2. **Conversation**: rolls, the Warden's actions and the journal are one thread, with a box to write in.
3. **Story**: one sentence says how things stand, one question asks what to do.
4. **Cards**: each character is a card on the table; HP is a row of hearts to click; events are drawn from a deck.

`concepts.py` prepares the data, `_engine.html` holds the page's real action forms (hidden), `_shared.html` the character
sheet and the drawer with everything else. Delete all of it once a direction is chosen; rewrite the winner properly.
The first round (three re-arrangements of today's page) is in this branch's first commit.
