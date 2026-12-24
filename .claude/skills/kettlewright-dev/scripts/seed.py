"""Seed an empty Kettlewright dev database. Does nothing if users exist.

Users (password "password"): warden, ann, bob, cara (@example.com). cara has nothing yet: no characters,
parties or campaigns (for empty pages).
warden owns campaign "Twin Lakes" (CAS-1 added, plus an empty homebrew module) with
party "The Lamplighters" (ann's Ada Vell, bob's Brann Holt) and "The Ferrymen";
a second campaign "Old Roads"; and a party without a campaign, "Loose Ends".
Twin Lakes also has hex maps (#520), made through the app's own routes (seed_hex_maps):
"The Marsh Reach" (flat top, painted, named hexes, places and an NPC in hexes, revealed to The Lamplighters
under fog with the party placed and a travel log) and "Frostspine Passes" (pointy top, private, a draft).
"The Lakeshore Road" is a pointcrawl (forest kind) of four points and their paths, revealed to The Lamplighters with
the party placed at the first point (#604: Travel between points, a journey in watches).
KW_SEED_PLAY=1 also puts The Lamplighters mid-session (seed_play): two more characters (dan, eve), wounds and a
condition, gear in storage, a hireling, monsters, jobs, journal entries and rolls.
Run from the repo root with PYTHONPATH=. and the dev env (devsite.sh does this).
"""

import json
import os
import sys

from app import application as app
from app.models import db, User, Character, Party, Campaign, PointcrawlMap
from app.lib.campaign_parties import create_campaign, create_party
from app.lib.modules import add_module, create_module
from app.lib import hexes

PASSWORD = 'password'


def user(username):
    u = User(username=username, email=f'{username}@example.com', confirmed=True)
    u.password = PASSWORD
    db.session.add(u)
    db.session.flush()
    return u


def character(owner, name, party, portrait, **extra):
    fields = dict(
        owner=owner.id,
        owner_username=owner.username,
        name=name,
        url_name=name.lower().replace(' ', '-'),
        background='Custom',
        custom_background='Wanderer',
        edition='2e',
        strength=10,
        strength_max=11,
        dexterity=12,
        dexterity_max=12,
        willpower=9,
        willpower_max=9,
        hp=4,
        hp_max=4,
        gold=10,
        armor='1',
        deprived=False,
        panicked=False,
        dead=False,
        items=json.dumps(
            [
                {'id': 1, 'name': 'Torch', 'tags': [], 'location': 0, 'description': ''},
                {'id': 2, 'name': 'Sword', 'tags': ['d8'], 'location': 0, 'description': ''},
            ]
        ),
        containers=json.dumps([{'id': 0, 'name': 'Main', 'slots': 10}, {'id': 1, 'name': 'Belt Pouch', 'slots': 1}]),
        description='Tall, quiet, smells of lamp oil.',
        traits='',
        notes='',
        bonds='Owes the ferryman a favor.',
        omens='A crow follows them.',
        scars='',
        custom_image=False,
        image_url=portrait,
        party_id=party.id,
    )
    fields.update(extra)
    c = Character(**fields)
    db.session.add(c)
    db.session.flush()
    party.members = json.dumps(json.loads(party.members or '[]') + [c.id])
    return c


def seed_hex_maps(warden_id, ann_id, bob_id, party_id):
    """Hex maps through the real routes, as the Warden and players would make them."""
    import re

    app.config['WTF_CSRF_ENABLED'] = False

    def client(user_id):
        c = app.test_client()
        with c.session_transaction() as session:
            session['_user_id'], session['_fresh'] = str(user_id), True
        return c

    def ok(response, *codes):
        assert response.status_code in (codes or (200, 302)), (
            response.status_code,
            response.get_data(as_text=True)[:300],
        )
        return response

    w = client(warden_id)

    def new_map(title, draft=None):
        response = ok(
            w.post(
                '/maps/new',
                data={
                    'campaign_id': 1,
                    'title': title,
                    'kind': 'hex',
                    'draft': json.dumps(draft or {'nodes': [], 'edges': []}),
                },
            ),
            302,
        )
        page = w.get(response.location, follow_redirects=True).get_data(as_text=True)
        if not re.search(r'/maps/(\d+)/data', page):
            page = w.get(re.search(r'href="(/maps/\d+/edit)"', page)[1]).get_data(as_text=True)
        return int(re.search(r'/maps/(\d+)/', page)[1])

    def save(map_id, **changes):
        graph = w.get(f'/maps/{map_id}/data').json
        graph.update(changes)
        ok(w.post(f'/maps/{map_id}/data', data={'graph': json.dumps(graph)}))
        return w.get(f'/maps/{map_id}/data').json

    def npc(title, body):
        response = ok(
            w.post('/materials/new', data={'category': 'npc', 'title': title, 'body': body, 'campaign_id': 1}), 302
        )
        return int(re.search(r'/materials/(\d+)/edit', response.location)[1])

    # The Marsh Reach: 12x10, flat top. Water to the west, marsh, then forest, hills and mountains east.
    marsh = new_map('The Marsh Reach')
    grid = hexes.default_grid()
    cells = {}
    for col in range(grid['cols']):
        for row in range(grid['rows']):
            terrain = (
                'water'
                if col < 2
                else 'swamp'
                if col < 4
                else 'plains'
                if col < 6 and row > 3
                else 'forest'
                if col < 8
                else 'hills'
                if col < 10
                else 'mountains'
            )
            if (col, row) in ((5, 1), (6, 2), (4, 0)):
                terrain = 'forest'
            if (col, row) in ((7, 8), (8, 8), (8, 9)):
                terrain = 'water'
            if col == 11 and row < 3:
                terrain = 'tundra'
            cells[f'{col},{row}'] = {'terrain': terrain}
    names = {
        '1,4': 'Grey Shallows',
        '3,5': 'Weeping Fen',
        '4,6': 'Ferry Landing',
        '6,3': 'Old Wood',
        '8,8': 'Mirror Tarn',
        '9,2': 'Barrow Downs',
        '11,1': 'Frostspine',
    }
    for key, name in names.items():
        cells[key]['name'] = name
    grid['cells'] = cells

    def at(key, n=0):
        x, y = hexes.center(grid, *hexes.parse_key(key))
        return round(x + (n - 0.5) * 18 * (n > 0)), round(y + 14 * (n > 0))  # The canvas keeps whole pixels.

    hag = npc('Mother Sedge', 'A bog witch who trades cures for secrets. Knows the safe paths through the fen.')
    places = [
        (
            '4,6',
            'Ferry Landing',
            'settlement',
            'A rope ferry and three huts on stilts. The ferryman waits for coin.',
            True,
        ),
        ('6,3', 'Hollow Oak', 'lair', 'A hollowed oak where something large sleeps through the day.', False),
        ('9,2', 'The Barrow', 'dungeon', 'An old barrow, its stone door ajar.', False),
        ('8,8', 'Drowned Shrine', 'curiosity', 'A shrine half under the tarn. Coins glint below.', False),
    ]
    nodes = [
        {
            'id': f'new-node-{i}',
            'number': i + 1,
            'x': at(key)[0],
            'y': at(key)[1],
            'title': title,
            'body': body,
            'category': category,
            'reveal': reveal,
        }
        for i, (key, title, category, body, reveal) in enumerate(places)
    ]
    x, y = at('3,5', 1)
    nodes.append(
        {
            'id': 'new-node-hag',
            'entry_id': hag,
            'number': 5,
            'x': x,
            'y': y,
            'title': 'Mother Sedge',
            'body': '',
            'category': 'npc',
            'reveal': False,
        }
    )
    save(marsh, hex_grid=grid, nodes=nodes)
    with app.app_context():
        entry = db.session.get(PointcrawlMap, marsh).entry_id
    ok(
        w.post(
            f'/materials/{entry}/reveal',
            data={'party_ids': str(party_id), f'version_{party_id}': 0, 'mode': 'everything'},
        )
    )

    def fog(operation):
        version = w.get(f'/party/{party_id}/map/{marsh}/state').json['fog_version']
        ok(
            w.post(
                f'/party/{party_id}/map/{marsh}/fog',
                data={'payload': json.dumps({'operation': operation, 'fog_version': version})},
            )
        )

    fog({'id': 'seed-hide', 'type': 'hide_all'})
    fog({'id': 'seed-start', 'type': 'reveal_hex', 'hexes': ['4,6', '3,6', '5,6', '4,5', '4,7', '3,7', '5,7']})
    ok(w.post(f'/party/{party_id}/map/{marsh}/travel', data={'hex': '4,6'}))
    for user_id, key in ((ann_id, '4,5'), (bob_id, '3,5'), (ann_id, '3,4')):
        ok(client(user_id).post(f'/party/{party_id}/map/{marsh}/travel', data={'hex': key}))

    # Frostspine Passes: a small pointy-top draft, private, partly painted.
    frost = new_map('Frostspine Passes')
    small = {**hexes.default_grid(), 'orientation': 'pointy', 'size': 70, 'cols': 8, 'rows': 6}
    small['cells'] = {
        f'{c},{r}': {'terrain': 'mountains' if (c + r) % 3 else 'tundra'} for c in range(8) for r in range(6) if c > 1
    }
    small['cells']['4,2'] = {'terrain': 'tundra', 'name': 'Wolf Gate'}
    save(frost, hex_grid=small)

    # The Lakeshore Road (#604): a pointcrawl the party travels between points of.
    stops = [
        ('Lamplight Inn', 'The party\'s lodgings, by the east lake.', 120, 120),
        ('Reed Ford', 'A shallow ford, watched by herons.', 380, 220),
        ('Old Mill', 'A burnt mill. Something nests in the wheel.', 640, 140),
        ('Twin Lakes Ferry', 'The ferry across to the west lake.', 560, 420),
    ]
    draft = {
        'nodes': [
            {'id': f'new-node-{i}', 'number': i + 1, 'x': x, 'y': y, 'title': title, 'body': body}
            for i, (title, body, x, y) in enumerate(stops)
        ],
        'edges': [
            {
                'id': f'new-edge-{i}',
                'source': f'new-node-{a}',
                'target': f'new-node-{b}',
                'title': 'Lakeshore path',
                'body': 'Mud and reeds.',
                'path_type': 'standard',
            }
            for i, (a, b) in enumerate(((0, 1), (1, 2), (1, 3)))
        ],
    }
    response = ok(
        w.post(
            '/maps/new',
            data={'campaign_id': 1, 'title': 'The Lakeshore Road', 'kind': 'forest', 'draft': json.dumps(draft)},
        ),
        302,
    )
    page = w.get(response.location, follow_redirects=True).get_data(as_text=True)
    if not re.search(r'/maps/(\d+)/data', page):
        page = w.get(re.search(r'href="(/maps/\d+/edit)"', page)[1]).get_data(as_text=True)
    road = int(re.search(r'/maps/(\d+)/', page)[1])
    graph = w.get(f'/maps/{road}/data').json
    with app.app_context():
        entry = db.session.get(PointcrawlMap, road).entry_id
    for entry_id in [entry] + [node['entry_id'] for node in graph['nodes']]:
        ok(
            w.post(
                f'/materials/{entry_id}/reveal',
                data={'party_ids': str(party_id), f'version_{party_id}': 0, 'mode': 'everything'},
            )
        )
    first = min(graph['nodes'], key=lambda node: node['number'])['id']
    ok(w.post(f'/party/{party_id}/map/{road}/travel', data={'node': str(first)}), 200, 400)  # 400 before #604.
    return marsh, frost, road


def seed_play(warden_id, ann_id, party_id):
    """The Lamplighters mid-session: a full page to judge a layout by. Hireling, monsters and journal through the
    app's routes (after seed_hex_maps, which turns CSRF off); the rest straight into the database."""
    from app.models import Job, PartyRoll

    with app.app_context():
        party = db.session.get(Party, party_id)
        dan, eve = user('dan'), user('eve')
        ada, brann = (Character.query.filter_by(url_name=url).one() for url in ('ada-vell', 'brann-holt'))
        ada.background, ada.custom_background, ada.hp, ada.hp_max, ada.gold = 'Aurifex', '', 3, 5, 34
        brann.background, brann.custom_background, brann.hp, brann.hp_max = 'Hexenbane', '', 0, 6
        brann.strength, brann.strength_max, brann.deprived, brann.gold = 7, 14, True, 12
        character(dan, 'Wren Ashby', party, 'fairy/fairy1.png', background='Fungal Forager', custom_background='',
                  hp=4, hp_max=4, strength=8, strength_max=8, dexterity=15, dexterity_max=15, gold=58)  # fmt: skip
        character(eve, 'Tobias Fenn', party, 'humanoid/humanoid10.png', background='Greenwise', custom_background='',
                  hp=2, hp_max=3, willpower=13, willpower_max=14, gold=7)  # fmt: skip
        gear = [('Rope (25ft)', []), ('Lantern', []), ('Lamp Oil', ['uses']), ('Rations', ['uses']), ('Silver Chalice', ['petty'])]
        party.items = json.dumps(
            [
                {'id': i + 1, 'name': name, 'tags': tags, 'location': 0, 'description': '', 'uses': 3}
                for i, (name, tags) in enumerate(gear)
            ]
        )
        party.calendar_day, party.calendar_watch, party.calendar_nights = 11, 1, 7
        module = next(m for m in party.campaign.modules if m.title == 'Homebrew')
        for title, pay, status in (
            ('Clear the old mill', '60 gp', 'taken'),
            ('Find the missing ferryman', '40 gp and a favor', 'posted'),
            ('Marsh lights', '25 gp', 'posted'),
        ):
            db.session.add(
                Job(campaign_id=party.campaign_id, module_id=module.id, title=title, pay=pay, status=status,
                    details='Ask at the inn.', party_id=party.id if status == 'taken' else None)
            )  # fmt: skip
        db.session.commit()

    def post(user_id, url, **data):
        c = app.test_client()
        with c.session_transaction() as session:
            session['_user_id'], session['_fresh'] = str(user_id), True
        response = c.post(url, data=data)
        assert response.status_code in (200, 302), (url, response.status_code, response.get_data(as_text=True)[:300])

    post(warden_id, f'/parties/{party_id}/hirelings/add', template='Custom', name='Old Marta')
    post(
        warden_id,
        f'/parties/{party_id}/monsters',
        monster_markdown='# Mill Rat\n\n2 HP, 6 STR, 14 DEX, 4 WIL, bite (d4)\n\n- Flees from bright light.',
    )
    post(ann_id, f'/party/{party_id}/journal', title='The ford at dusk', day='10',
         text='Herons watched us cross. Brann lost his footing and half his temper.', **{'as': 'c1'})  # fmt: skip
    with app.app_context():
        for name, result in (
            ('Ada Vell', 'DEX save: 9 vs 12, success'),
            ('Wren Ashby', 'd6: 4'),
            ('warden', 'Wilderness Events: Sign, wet footprints lead off the path'),
            ('Brann Holt', 'STR save: 16 vs 7, failure'),
            ('warden', 'Die of Fate (d6): 2'),
            ('warden', 'Travel: the party reaches the Old Mill. Now afternoon watch.'),
        ):
            db.session.add(PartyRoll(party_id=party_id, character_name=name, result=result))
        db.session.commit()


with app.app_context():
    if User.query.first() is not None:
        print('Database already seeded (devsite.sh reset for a fresh one).')
        sys.exit()
    warden, ann, bob = user('warden'), user('ann'), user('bob')
    user('cara')  # Nothing of their own yet: every empty page.
    campaign = create_campaign(warden.id, 'Twin Lakes')
    db.session.flush()
    party = campaign.parties[0]
    party.name = 'The Lamplighters'
    create_party(campaign, 'The Ferrymen')
    add_module(campaign, 'cas-1')
    create_module(campaign, 'Homebrew')
    other = create_campaign(warden.id, 'Old Roads')
    db.session.flush()
    loose = create_party(other, 'Loose Ends')
    db.session.flush()
    loose.campaign = None
    character(ann, 'Ada Vell', party, 'aqua/aqua1.png')
    character(bob, 'Brann Holt', party, 'brute/brute1.png')
    db.session.commit()
    ids = warden.id, ann.id, bob.id, party.id

# Outside the app context: each request gets its own, so Flask-Login doesn't keep the first user for all.
marsh, frost, road = seed_hex_maps(*ids)
if os.environ.get('KW_SEED_PLAY'):
    seed_play(ids[0], ids[1], ids[3])
with app.app_context():
    print('Seeded. Log in as warden / ann / bob / cara (empty) @example.com, password "password".')
    for c in Campaign.query.all():
        print(f'  campaign {c.id} {c.name}: /campaigns/{c.id}/')
    for p in Party.query.all():
        print(f'  party {p.id} {p.name}: /users/{p.owner_username}/parties/{p.party_url}/ (join code {p.join_code})')
    for ch in Character.query.all():
        print(f'  character {ch.name}: /users/{ch.owner_username}/characters/{ch.url_name}/')
    print(f'  hex map The Marsh Reach: /maps/{marsh}/edit (party view /party/{ids[3]}/map/{marsh}/)')
    print(f'  hex map Frostspine Passes (private draft): /maps/{frost}/edit')
    print(f'  pointcrawl The Lakeshore Road: /maps/{road}/edit (party view /party/{ids[3]}/map/{road}/)')
