"""The weather of a party's day: the Player's Guide's Weather table on the party page (app/lib/weather.py)."""

import json
import random

import pytest

from app.lib import calendar, weather
from app.lib.campaign_parties import DEFAULT_CONTAINERS
from app.models import Party, PartyRoll, User, db
from tests.helpers import login

VALD = json.load(open('system/cairn/content/calendar.json', encoding='utf-8'))
TABLE = json.load(open('system/cairn/content/generators/weather.json', encoding='utf-8'))['Weather']


@pytest.fixture
def table(app_with_babel):
    app = app_with_babel
    with app.app_context():
        db.session.add_all(
            [User(id=1, username='warden', email='w@example.com'), User(id=2, username='ann', email='a@example.com')]
        )
        db.session.add(
            Party(
                id=1,
                name='Twin Lakes',
                owner=1,
                owner_username='warden',
                party_url='twin-lakes',
                members='[]',
                items='[]',
                containers=DEFAULT_CONTAINERS,
                join_code='JOIN1',
            )
        )
        db.session.commit()
    return app


def test_the_calendar_names_the_tables_seasons_and_kinds():
    assert {s['name']: s['weather'] for s in VALD['seasons']} == {
        'Dead': 'Winter',
        'Dry': 'Spring',
        'Wet': 'Summer',
        'Harvest': 'Fall',
    }
    assert set(VALD['weather_kinds']) == {sky for skies in VALD['weather'].values() for sky in skies}
    assert set(VALD['weather_kinds'].values()) <= set(TABLE['Difficulty'])
    assert set(weather.ICONS) == set(TABLE['Difficulty'])


def test_a_new_day_rolls_its_seasons_weather(table):
    with table.test_request_context():
        party = db.session.get(Party, 1)
        assert weather.today(party) is None and calendar.view(party)['weather'] is None
        for seed in range(30):
            line = calendar.advance(party, rng=random.Random(seed))
            season = calendar.date(party.calendar_day, VALD)['season']
            today = weather.today(party)
            assert today['kind'] in TABLE['Types'][weather.calendar_season(party)]
            # The calendar's words only when they mean the same weather, so the two never disagree.
            if today['sky']:
                assert today['sky'] in VALD['weather'][season] and VALD['weather_kinds'][today['sky']] == today['kind']
            assert line.endswith(weather.view(party)['text'])
            assert weather.view(party)['effect'] == TABLE['Difficulty'][today['kind']]['Effect']


def test_weather_belongs_to_its_day(table):
    with table.test_request_context():
        party = db.session.get(Party, 1)
        weather.set_kind(party, 'Extreme')
        assert weather.view(party)['kind'] == 'Extreme'
        party.calendar_day += 5
        assert weather.view(party) is None


def test_a_day_count_follows_the_season_the_warden_rolled_for(table):
    with table.test_request_context():
        party = db.session.get(Party, 1)
        party.calendar_style = 'days'
        assert calendar.advance(party) == 'Day 2' and weather.today(party) is None
        assert weather.roll(party) is None  # No season is known yet.
        weather.roll(party, 'Winter')
        assert calendar.advance(party).startswith('Day 3 · ')
        assert weather.today(party)['season'] == 'Winter' and weather.today(party)['sky'] is None


def test_the_warden_rolls_or_chooses_it_and_everyone_sees_it(table):
    warden, stranger = login(table.test_client(), 1), login(table.test_client(), 2)
    party_page = '/users/warden/parties/twin-lakes/'
    page = warden.get(party_page).get_data(as_text=True)
    assert 'not rolled yet' in page[page.index('id="party-weather"') :]
    assert stranger.post('/party/1/weather', data={'action': 'roll'}).status_code == 403
    assert warden.post('/party/1/weather', data={'action': 'roll', 'season': 'Monsoon'}).status_code == 400
    assert warden.post('/party/1/weather', data={'action': 'set', 'kind': 'Frogs'}).status_code == 400
    assert warden.post('/party/1/weather', data={'action': 'roll'}).status_code == 302
    assert warden.post('/party/1/weather', data={'action': 'set', 'kind': 'Catastrophic'}).status_code == 302
    with table.app_context():
        assert [r.result for r in PartyRoll.query.order_by(PartyRoll.id)][-1] == (
            'Weather: Catastrophic. Most parties cannot travel under these conditions.'
        )
    page = warden.get(party_page).get_data(as_text=True)
    side = page[page.index('id="party-calendar"') : page.index('id="party-nav"')]
    assert 'party-weather' in side and 'Catastrophic' in side
    assert 'travel-weather' in page  # Said again where the party travels.
    assert 'calendar-weather' in warden.get('/party/1/calendar').get_data(as_text=True)


def test_a_system_without_a_weather_table_has_none(table, monkeypatch):
    monkeypatch.setattr(weather, 'table', lambda translated=False: None)
    warden = login(table.test_client(), 1)
    assert 'id="party-weather"' not in warden.get('/users/warden/parties/twin-lakes/').get_data(as_text=True)
    assert warden.post('/party/1/weather', data={'action': 'roll'}).status_code == 404
    with table.test_request_context():
        line = calendar.advance(db.session.get(Party, 1))
        assert line.split(' · ')[-1] in VALD['weather']['Harvest']  # The calendar's own words, as before.
