"""The weather of a party's day: the Player's Guide's Weather table (the one in Tools), kept on the party's current day.

Party.weather is {'day', 'season', 'kind', 'sky'}: the calendar_day it is for (another day has no weather until it is
rolled), the table's season, its kind ('Unpleasant') and, where the calendar's table has one that fits, the sky in its
words ('Light snow'). The keys are the tables' English ones; view() and line() say them in the reader's language.

A new day rolls its weather by itself when the season is known: from the game system's calendar (its seasons name the
table's in calendar.json), or, on a day count, the season the Warden last rolled for. What the weather does to a journey
is the Warden's to apply: the party page says it, and nothing changes the travel rolls.
"""

from __future__ import annotations

import random
from typing import Any, TYPE_CHECKING

from flask_babel import _

from app.lib.translations import translate_term

if TYPE_CHECKING:
    from random import Random
    from types import ModuleType

    from app.models.party import Party

ICONS = {
    'Nice': 'fa-sun',
    'Fair': 'fa-cloud-sun',
    'Unpleasant': 'fa-cloud-rain',
    'Inclement': 'fa-cloud-showers-heavy',
    'Extreme': 'fa-wind',
    'Catastrophic': 'fa-tornado',
}


def table(translated: bool = False) -> dict[str, Any] | None:
    """The game system's Weather table ({'Types': {season: kinds}, 'Difficulty': {kind: effect}}), or None."""
    from app.lib.tool_tables import load_tables

    data = load_tables(translated).get('Weather')
    return data if isinstance(data, dict) and data.get('Types') and data.get('Difficulty') else None


def label(term: str) -> str:
    """A season's or a kind's name in the reader's language, as Tools says it."""
    from app.lib.generator_labels import TERMS

    context, text = TERMS.get(term, (None, term))
    return translate_term(text, context)


def calendar_season(party: Party) -> str | None:
    """The table's season on the party's day, from the game system's calendar; None on a day count or without one."""
    from app.lib import calendar

    if calendar.mode(party) != 'system':
        return None
    data = calendar.loaded()
    season = calendar.date(party.calendar_day, data)['season']
    return next((entry.get('weather') for entry in data.get('seasons') or [] if entry['name'] == season), None)


def season(party: Party) -> str | None:
    """The season to roll for: the calendar's, else the last one the Warden chose."""
    found = calendar_season(party) or (party.weather or {}).get('season')
    data = table()
    return found if data and found in data['Types'] else None


def _skies(party: Party, kind: str) -> list[str]:
    """The calendar's own words for this kind of weather in the party's season ('Light snow'); [] if it has none."""
    from app.lib import calendar

    if calendar.mode(party) != 'system':
        return []
    data = calendar.loaded()
    kinds = data.get('weather_kinds') or {}
    today = calendar.date(party.calendar_day, data)['season']
    return [sky for sky in (data.get('weather') or {}).get(today) or [] if kinds.get(sky) == kind]


def set_kind(
    party: Party, kind: str, season_name: str | None = None, rng: ModuleType | Random = random
) -> dict[str, Any]:
    """Give the party's day this kind of weather (a key of the table); ValueError if there's no such kind."""
    data = table()
    if data is None or kind not in data['Difficulty']:
        raise ValueError('No such weather.')
    known = season_name or season(party)
    # Rolled for a season other than the day's (a journey to the far north): the calendar's sky wouldn't fit it.
    own = known == calendar_season(party)
    skies = _skies(party, kind) if own else []
    weather = {
        'day': party.calendar_day or 0,
        'season': known,
        'kind': kind,
        'sky': skies[rng.randint(1, len(skies)) - 1] if skies else None,
    }
    party.weather = weather
    return weather


def roll(party: Party, season_name: str | None = None, rng: ModuleType | Random = random) -> dict[str, Any] | None:
    """Roll the day's weather for a season (the day's own by default). None when the season isn't known; ValueError if
    the table has no such season."""
    data = table()
    chosen = season_name or season(party)
    if data is None or chosen is None:
        return None
    if chosen not in data['Types']:
        raise ValueError('No such season.')
    kinds = data['Types'][chosen]
    return set_kind(party, kinds[rng.randint(1, len(kinds)) - 1], chosen, rng)


def today(party: Party) -> dict[str, Any] | None:
    """What Party.weather says of the party's current day, or None (not rolled, or another day's)."""
    saved, data = party.weather, table()
    if not saved or data is None or saved.get('day') != (party.calendar_day or 0):
        return None
    return saved if saved.get('kind') in data['Difficulty'] else None


def view(party: Party) -> dict[str, Any] | None:
    """The day's weather for the party page: {'kind', 'text', 'icon', 'effect', 'examples', 'season'}, or None."""
    from app.lib import calendar

    saved, words = today(party), table(translated=True)
    if saved is None or words is None:
        return None
    kind = label(saved['kind'])
    details = words['Difficulty'][saved['kind']]
    return {
        'kind': kind,
        'text': f'{calendar.name(saved["sky"])} ({kind})' if saved.get('sky') else kind,
        'icon': ICONS.get(saved['kind'], 'fa-cloud'),
        'effect': details.get('Effect', ''),
        'examples': details.get('Examples', ''),
        'season': label(saved['season']) if saved.get('season') else None,
    }


def panel(party: Party) -> dict[str, Any] | None:
    """What the Warden's controls need: the day's weather, and the seasons and kinds to choose from; None if the game
    system has no Weather table."""
    data = table()
    if data is None:
        return None
    return {
        'today': view(party),
        'season': season(party),
        'seasons': [(key, label(key)) for key in data['Types']],
        'kinds': [(key, label(key)) for key in data['Difficulty']],
        'kind': (today(party) or {}).get('kind'),
    }


def line(party: Party) -> str:
    """The roll history's line for weather the Warden rolled or chose."""
    shown = view(party)
    if shown is None:
        return ''
    return _('Weather: %(weather)s. %(effect)s', weather=shown['text'], effect=shown['effect']).strip()
