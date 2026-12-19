"""Where a page's time goes: SQL (count, time, repeats), Jinja render net of SQL, the rest of the view.

python -I profile_page.py <user> <path> [<path> ...]   (run from the repo root, with the app's env vars)
"""
import os
import re
import sys
import time
from collections import Counter

sys.path.insert(0, os.getcwd())
from sqlalchemy import event  # noqa: E402

from app import create_app, db  # noqa: E402

if os.environ.get('LABELS_CACHE'):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import labels_cache  # noqa: F401

app = create_app()
if os.environ.get('NOCACHE'):
    from app.lib import rich_content as _rc

    @app.before_request
    def _clear_caches():
        for name in ('_render_content', '_render_inline'):
            if hasattr(_rc, name):
                getattr(_rc, name).cache_clear()
client = app.test_client()
user, paths = sys.argv[1], sys.argv[2:]
page = client.get('/login')
token = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', page.data).group(1).decode()
client.post('/login', data={'csrf_token': token, 'email': f'{user}@example.com', 'password': 'password'})

state = {'in_render': False, 'sql_n': 0, 'sql_t': 0.0, 'render_sql_n': 0, 'render_sql_t': 0.0, 'render_t': 0.0,
         'stmts': Counter()}

with app.app_context():
    engine = db.engine


@event.listens_for(engine, 'before_cursor_execute')
def before(conn, cursor, statement, params, context, executemany):
    conn.info.setdefault('t0', []).append(time.perf_counter())


@event.listens_for(engine, 'after_cursor_execute')
def after(conn, cursor, statement, params, context, executemany):
    dt = time.perf_counter() - conn.info['t0'].pop()
    state['sql_n'] += 1
    state['sql_t'] += dt
    state['stmts'][re.sub(r'\s+', ' ', statement)[:110]] += 1
    if state['in_render']:
        state['render_sql_n'] += 1
        state['render_sql_t'] += dt


import jinja2.environment  # noqa: E402

orig_render = jinja2.environment.Template.render


def render(self, *a, **k):
    outer = state['in_render']
    state['in_render'] = True
    t = time.perf_counter()
    try:
        return orig_render(self, *a, **k)
    finally:
        if not outer:
            state['render_t'] += time.perf_counter() - t
            state['in_render'] = False


jinja2.environment.Template.render = render

N = int(os.environ.get('N', 30))
for path in paths:
    for _ in range(5):
        client.get(path)
    for k in ('sql_n', 'sql_t', 'render_sql_n', 'render_sql_t', 'render_t'):
        state[k] = 0
    state['stmts'].clear()
    t0 = time.perf_counter()
    for _ in range(N):
        resp = client.get(path)
    total = (time.perf_counter() - t0) / N * 1000
    q = state['sql_n'] / N
    sql = state['sql_t'] / N * 1000
    rq = state['render_sql_n'] / N
    render_net = (state['render_t'] - state['render_sql_t']) / N * 1000
    other = total - sql - render_net
    print(f"{path} [{resp.status_code}, {len(resp.data) // 1024} KB]: {total:.1f} ms = SQL {sql:.1f} ms ({q:.0f} queries,"
          f" {rq:.0f} of them from templates) + Jinja {render_net:.1f} ms + rest {other:.1f} ms")
    if os.environ.get('TOP'):
        for stmt, n in state['stmts'].most_common(int(os.environ['TOP'])):
            print(f"    {n / N:4.0f}x  {stmt}")
