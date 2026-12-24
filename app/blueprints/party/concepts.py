"""PROTOTYPE (throwaway): what the party page's four redesigns (?variant=1..4, debug mode only) show, from real data."""

from __future__ import annotations

import re
from typing import Any

from flask import url_for
from flask_login import current_user

from app.lib import calendar, hexes, journal
from app.lib.campaigns import revealed_maps
from app.models import Character, JournalEntry, Party, PartyRoll
from kettlewright import system

VARIANTS = {'1': 'Map', '2': 'Conversation', '3': 'Story', '4': 'Cards'}
# How a place reads in a sentence, by terrain.
IN = {
    'plains': 'on the plains',
    'forest': 'in the forest',
    'hills': 'in the hills',
    'mountains': 'in the mountains',
    'swamp': 'in the marsh',
    'water': 'on the water',
    'desert': 'in the desert',
    'tundra': 'on the tundra',
}


def people(characters: list[Character], online: set[int | None] | None) -> list[dict[str, Any]]:
    rules = system()
    shown = []
    for c in characters:
        hp, most = c.hpValue()[0] or 0, c.hp_max or 0
        active = [x for x in rules.conditions if x.key in rules.active_conditions(c)]
        shown.append(
            {
                'id': c.id,
                'name': c.name,
                'first': c.name.split()[0],
                'background': c.background,
                'portrait': c.portrait_src,
                'url': url_for('main.character', username=c.owner_username, url_name=c.url_name),
                'mine': c.owner == current_user.id,
                'player': c.owner_username,
                'online': online is not None and c.owner in online,
                'hp': hp,
                'hp_max': most,
                'share': round(100 * hp / most) if most else 0,
                'state': 'down' if most and hp == 0 else 'hurt' if hp < most else 'fine',
                'stats': [
                    {
                        'key': s.key,
                        'abbr': s.abbr,
                        'now': c.get_stat(s.key, 0) or 0,
                        'max': c.get_stat(s.key + '_max', 0) or 0,
                    }
                    for s in rules.stats
                    if s.key != 'hp'
                ],
                'armor': rules.armor_label(c.armorValue()),
                'gold': c.gold or 0,
                'free': c.freeMainSlots(),
                'conditions': [x.label for x in active],
            }
        )
    return sorted(shown, key=lambda p: not p['mine'])


def hex_map(party: Party, warden: bool) -> dict[str, Any] | None:
    """The party's first hex map it stands on, as shapes to draw. A player never gets a hex the fog covers."""
    for pointcrawl, row in revealed_maps(party.id):
        travel = row.travel or {}
        if pointcrawl.kind != 'hex' or not travel.get('hex'):
            continue
        grid, fog = pointcrawl.hex_grid or hexes.default_grid(), row.fog or {}
        clear: set[str] = set()
        for stroke in fog.get('strokes', []):
            if stroke.get('type') == 'reveal_hex':
                clear |= set(stroke['hexes'])
            elif stroke.get('type') == 'cover_hex':
                clear -= set(stroke['hexes'])
        here = hexes.cell_of(travel['hex'])
        cells = []
        for c in range(grid['cols']):
            for r in range(grid['rows']):
                key = f'{c},{r}'
                known = not fog.get('enabled') or key in clear
                x, y = hexes.center(grid, c, r)
                cell = grid['cells'].get(key, {}) if known or warden else {}
                cells.append(
                    {
                        'key': key,
                        'x': round(x, 1),
                        'y': round(y, 1),
                        'points': ' '.join(f'{a:.1f},{b:.1f}' for a, b in hexes.corners(grid, c, r)),
                        'known': known,
                        'terrain': cell.get('terrain'),
                        'name': cell.get('name'),
                        'near': hexes.distance(grid, here, (c, r)) == 1,
                        'here': (c, r) == here,
                    }
                )
        trail = [hexes.center(grid, *hexes.cell_of(step['hex'])) for step in travel.get('log', [])[:12]]
        spot = next(c for c in cells if c['here'])
        return {
            'id': pointcrawl.id,
            'title': row.title,
            'size': grid['size'],
            'cells': cells,
            'here': spot,
            'near': next((c['name'] for c in cells if c['near'] and c['known'] and c['name']), None),
            'trail': ' '.join(f'{x:.1f},{y:.1f}' for x, y in trail),
            'travel_url': url_for('campaigns.party_map_travel', party_id=party.id, map_id=pointcrawl.id),
            'url': url_for('campaigns.party_map_view', party_id=party.id, map_id=pointcrawl.id),
        }
    return None


def roll_words(result: str) -> dict[str, Any]:
    """A roll's line in its parts: what was rolled, the number, and how it went."""
    save = re.match(r'(?P<what>.+?): (?P<number>\d+) \w+ (?P<target>\d+)', result)
    if save:
        won = int(save['number']) <= int(save['target'])
        return {
            'what': save['what'],
            'number': save['number'],
            'detail': f'needed {save["target"]} or less',
            'won': won,
        }
    plain = re.match(r'(?P<what>.+?): (?P<number>\d+)$', result)
    if plain:
        return {'what': plain['what'], 'number': plain['number'], 'detail': None, 'won': None}
    event = re.match(r'(?P<what>.+?) \(\w+: \d+\): (?P<text>.+)', result, re.S)
    if event:
        return {'what': event['what'], 'text': event['text'], 'number': None, 'won': None}
    what, colon, text = result.partition(': ')
    what, text = re.sub(r' \([^)]*\)$', '', what), text or result
    return {'what': what if colon else None, 'text': text[:1].upper() + text[1:], 'number': None, 'won': None}


def feed(party: Party, everyone: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rolls, the Warden's actions and the journal in one thread by day, oldest first."""
    by_name = {p['name']: p for p in everyone}
    warden = party.owner_username
    events: list[tuple[Any, dict[str, Any]]] = []
    for roll in PartyRoll.latest(party.id, current_user.id):
        ours = roll.character_name in ('Warden', warden)
        who = by_name.get(roll.character_name)
        events.append(
            (
                (roll.calendar_day or 0, roll.created_at.replace(tzinfo=None), roll.id),
                {
                    'kind': 'roll',
                    'warden': ours,
                    'who': 'Warden' if ours else roll.character_name,
                    'portrait': who['portrait'] if who else None,
                    'mine': (who['mine'] if who else False) or (ours and current_user.id == party.owner),
                    'private': roll.private_user_id is not None,
                    'at': roll.created_at,
                    **roll_words(roll.result),
                },
            )
        )
    for entry in JournalEntry.query.filter_by(party_id=party.id).order_by(JournalEntry.id.desc()).limit(20):
        who = by_name.get(entry.character_name)
        events.append(
            (
                (entry.day or 0, entry.created_at.replace(tzinfo=None), entry.id),
                {
                    'kind': 'journal',
                    'who': entry.character_name or ('Warden' if entry.user_id == party.owner else 'Player'),
                    'warden': not entry.character_name and entry.user_id == party.owner,
                    'portrait': who['portrait'] if who else None,
                    'mine': entry.user_id == current_user.id,
                    'title': entry.title,
                    'words': entry.text,
                    'at': entry.created_at,
                },
            )
        )
    days: list[dict[str, Any]] = []
    for (day, _at, _id), item in sorted(events, key=lambda e: e[0]):
        if not days or days[-1]['day'] != day:
            title = calendar.heading(party, day) if calendar.mode(party) != 'off' else ''
            days.append({'day': day, 'title': title, 'today': day == (party.calendar_day or 0), 'items': []})
        days[-1]['items'].append(item)
    return days


def names(group: list[dict[str, Any]]) -> str:
    first = [p['first'] for p in group]
    return first[0] if len(first) == 1 else f'{", ".join(first[:-1])} and {first[-1]}'


def concept(party: Party, characters: list[Character], online: set[int | None] | None) -> dict[str, Any]:
    warden = current_user.id == party.owner
    everyone = people(characters, online)
    world = hex_map(party, warden)
    when = calendar.view(party)
    watch = calendar.watch(party)
    place = IN.get(world['here']['terrain'] or '', 'in the wild') if world else 'on the road'
    if world and world['here']['name']:
        place = f'at {world["here"]["name"]}'
    troubles = []
    for state, words in (('down', ('is down', 'are down')), ('hurt', ('is hurt', 'are hurt'))):
        group = [p for p in everyone if p['state'] == state]
        if group:
            troubles.append({'state': state, 'names': names(group), 'verb': words[len(group) > 1]})
    days = feed(party, everyone)
    items = [i for d in days for i in d['items']]
    return {
        'people': everyone,
        'me': next((p for p in everyone if p['mine']), None),
        'map': world,
        'when': when,
        'watch': watch,
        'place': place,
        'near': world['near'] if world else None,
        'troubles': troubles,
        'days': days,
        'last': items[-1] if items else None,
        'voices': journal.voices(party, current_user.id),
    }
