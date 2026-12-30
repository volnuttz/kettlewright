"""Work a page used to repeat (translations, tables, a map's links) is done once, with the same result."""

from flask import g
from flask_babel import force_locale, get_translations, gettext
from sqlalchemy import event, inspect

from app.lib import data
from app.lib.article_references import tokens
from app.lib.calendar import calendar
from app.lib.campaigns import map_projection
from app.lib.generator_labels import generator_labels
from app.lib.monsters import monster_catalog
from app.models import Campaign, ContentEntry, MapNode, Module, PointcrawlMap, User, db
from kettlewright import system
from tests.helpers import login


def test_the_translations_are_kept_for_the_request_and_follow_force_locale(app):
    with app.test_request_context('/?lang=es'):
        spanish = gettext('Monsters')
        assert spanish != 'Monsters'
        assert get_translations() is get_translations()
        with force_locale('en'):
            assert gettext('Monsters') == 'Monsters'
            assert app.jinja_env.from_string("{{ _('Monsters') }}").render() == 'Monsters'
        assert gettext('Monsters') == spanish
        assert app.jinja_env.from_string("{{ _('Monsters') }}").render() == spanish
        assert g._flask_babel.kw_translations[1] is get_translations()


def test_translations_outside_a_context_are_empty():
    assert gettext('Monsters') == 'Monsters'


def test_generator_labels_are_kept_per_language_and_each_caller_gets_its_own(app):
    with app.test_request_context('/?lang=es'):
        spanish = generator_labels()
        spanish['Monsters'] = 'changed'
        assert generator_labels()['Monsters'] == gettext('Monsters')
    with app.test_request_context('/'):
        assert generator_labels()['Monsters'] == 'Monsters'


def test_the_bestiary_is_a_fresh_copy_each_time():
    first = monster_catalog()
    key = next(iter(first))
    name = first[key]['name']
    first[key]['name'] = 'changed'
    assert monster_catalog()[key]['name'] == name
    assert monster_catalog('oozejar')[key]['image_url'].startswith('oozejar/')


def test_the_calendar_is_read_once():
    assert calendar() is calendar()
    assert calendar() == system().content.load('calendar')
    assert system().content.shared('no-such-table') is None


def test_a_new_portrait_shows_up(tmp_path, monkeypatch):
    folder = tmp_path / 'images' / 'portraits'
    (folder / 'beast').mkdir(parents=True)
    (folder / 'a.webp').touch()
    monkeypatch.setattr(data, 'app_static_path', lambda: str(tmp_path))
    assert data.load_images(include_categories=True) == ['a.webp']
    data.load_images(include_categories=True).append('changed')
    (folder / 'beast' / 'b.png').touch()
    assert data.load_images(include_categories=True) == ['a.webp', 'beast/b.png']
    assert data.load_images() == ['a.webp']


def test_links_are_found_in_every_form():
    assert tokens('No links here') == []
    assert tokens('See [[Old Mill]] and [the ferry](ferry.md), then [[Old Mill]]') == ['Old Mill', 'ferry.md']


def _world(points):
    user = User(username='w', email='w@example.com', password_hash='x', confirmed=True)
    db.session.add(user)
    db.session.flush()
    campaign = Campaign(owner_id=user.id, name='C')
    module = Module(campaign=campaign, title='M')
    entry = ContentEntry(owner_id=user.id, campaign=campaign, module=module, category='map', title='Map', body='')
    drawn = PointcrawlMap(entry=entry, kind='dungeon')
    db.session.add_all([campaign, module, entry, drawn])
    for i in range(points):
        body = f'To [[Point {(i + 1) % points}]]'
        point = ContentEntry(
            owner_id=user.id, campaign=campaign, module=module, category='poi', title=f'Point {i}', body=body
        )
        db.session.add(MapNode(map=drawn, entry=point, number=i, x=0, y=0))
    db.session.commit()
    return user.id, campaign.id, drawn.id


def _count(run, engine=None):
    engine = engine or db.engine
    statements = []
    listener = lambda conn, cursor, statement, *rest: statements.append(statement)
    event.listen(engine, 'before_cursor_execute', listener)
    try:
        result = run()
    finally:
        event.remove(engine, 'before_cursor_execute', listener)
    return result, statements


def test_a_map_reads_its_campaigns_articles_once(app):
    with app.test_request_context('/'):
        map_id = _world(6)[2]
        db.session.expire_all()
        graph, statements = _count(lambda: map_projection(db.session.get(PointcrawlMap, map_id)))
        assert all(len(node['references']) == 1 for node in graph['nodes'])
        whole = [s for s in statements if 'content_entries.campaign_id = ?' in s and 'category !=' in s]
        assert len(whole) == 1


def test_the_wikis_queries_dont_grow_with_its_articles(app):
    with app.app_context():
        user_id, campaign_id, _map_id = _world(3)
        engine = db.engine
    client = login(app.test_client(), user_id)
    url = f'/campaigns/{campaign_id}/wiki/'

    def queries():
        page, statements = _count(lambda: client.get(url), engine)  # Outside a context: a session of its own.
        assert page.status_code == 200
        return page.get_data(as_text=True), len(statements)

    _page, few = queries()
    with app.app_context():
        module = db.session.get(Campaign, campaign_id).modules[0]
        for i in range(20):
            db.session.add(
                ContentEntry(
                    owner_id=user_id, campaign_id=campaign_id, module=module, category='note', title=f'N{i}', body='x'
                )
            )
        db.session.commit()
    page, many = queries()
    assert 'N19' in page
    assert many == few


def test_owner_lookups_have_indexes(app):
    with app.app_context():
        found = {
            (table, index['column_names'][0])
            for table in ('characters', 'parties', 'map_nodes')
            for index in inspect(db.engine).get_indexes(table)
        }
    assert {
        ('characters', 'owner'),
        ('parties', 'owner'),
        ('map_nodes', 'entry_id'),
        ('map_nodes', 'nested_map_id'),
    } <= found
