"""wsgi.py plus per-request counters in response headers, for bench.sh (X-Queries, X-Query-Ms, X-Total-Ms,
X-Top-Queries: the statements run most often, to spot N+1 loops). Never used in production."""

from gevent import monkey

monkey.patch_all()
import time  # noqa: E402 (after monkey.patch_all, as wsgi.py)
from flask import g  # noqa: E402 (after monkey.patch_all, as wsgi.py)
from sqlalchemy import event  # noqa: E402 (after monkey.patch_all, as wsgi.py)
from sqlalchemy.engine import Engine  # noqa: E402 (after monkey.patch_all, as wsgi.py)
from app import create_app  # noqa: E402 (after monkey.patch_all, as wsgi.py)

application = create_app()


@event.listens_for(Engine, 'before_cursor_execute')
def _before(conn, cursor, statement, params, context, executemany):
    conn.info.setdefault('t0', []).append(time.perf_counter())


@event.listens_for(Engine, 'after_cursor_execute')
def _after(conn, cursor, statement, params, context, executemany):
    t0 = conn.info['t0'].pop()
    try:
        g._q = getattr(g, '_q', 0) + 1
        g._qms = getattr(g, '_qms', 0.0) + (time.perf_counter() - t0) * 1000
        g._stmts = getattr(g, '_stmts', [])
        g._stmts.append(statement.split(' FROM ')[-1][:60] if ' FROM ' in statement else statement[:60])
    except RuntimeError:
        pass


@application.before_request
def _start():
    g._t0 = time.perf_counter()


@application.after_request
def _stop(response):
    response.headers['X-Queries'] = str(getattr(g, '_q', 0))
    response.headers['X-Query-Ms'] = f"{getattr(g, '_qms', 0.0):.1f}"
    response.headers['X-Total-Ms'] = f"{(time.perf_counter() - g._t0) * 1000:.1f}"
    import collections

    top = collections.Counter(getattr(g, '_stmts', [])).most_common(3)
    response.headers['X-Top-Queries'] = ' | '.join(f"{n}x {s}" for s, n in top).encode('ascii', 'replace').decode()
    return response
