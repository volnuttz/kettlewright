"""What a party was shown is built once per request, and again as soon as anything changes."""

from sqlalchemy import event, update

from app.lib.campaigns import known_entries, reveal_entry
from app.models import db, ContentEntry, Party, PartyPresentation
from test_campaigns import setup, create_entry, reveal  # noqa: F401  (setup is a fixture)


def count_queries(engine):
    statements = []
    event.listen(engine, 'before_cursor_execute', lambda *args: statements.append(args[2]))
    return statements


def test_known_entries_are_built_once_per_request(setup):  # noqa: F811
    app, client = setup
    mill = create_entry(client, title='Mill')
    assert reveal(client, mill).status_code == 302
    with app.app_context():
        statements = count_queries(db.engine)
        known = known_entries(1)
        assert set(known) == {mill} and statements
        built = len(statements)
        again = known_entries(1)
        assert again == known and len(statements) == built
        again.pop(mill)  # each caller gets its own dict
        assert mill in known_entries(1)
    with app.app_context():  # the next request builds it again
        statements = count_queries(db.engine)
        assert set(known_entries(1)) == {mill} and statements


def test_known_entries_see_every_change(setup):  # noqa: F811
    app, client = setup
    mill, ford = create_entry(client, title='Mill'), create_entry(client, title='Ford')
    assert reveal(client, mill).status_code == 302
    with app.app_context():
        assert set(known_entries(1)) == {mill}
        # A change waiting in the session: the query flushes it, as it did before the memo.
        reveal_entry(db.session.get_one(ContentEntry, ford), db.session.get_one(Party, 1))
        assert set(known_entries(1)) == {mill, ford}
        db.session.rollback()
        assert set(known_entries(1)) == {mill}
        # An UPDATE run directly.
        db.session.execute(update(PartyPresentation).values(published=False))
        assert known_entries(1) == {}
        db.session.rollback()
        assert set(known_entries(1)) == {mill}
        # A commit (another request in the same context, as the test client does here).
        assert reveal(client, ford).status_code == 302
        assert set(known_entries(1)) == {mill, ford}
    with app.app_context():  # autoflush off (the campaign pages): a pending change is not read, nor kept
        db.session.autoflush = False
        assert set(known_entries(1)) == {mill, ford}
        PartyPresentation.query.filter_by(party_id=1, entry_id=mill).one().published = False
        assert set(known_entries(1)) == {mill, ford}
        db.session.commit()
        assert set(known_entries(1)) == {ford}
