"""Log in, then time pages: median and p90 over N runs, with the app's own counters (from wsgi_measure.py).

bench.py <base url> <user or ""> <runs> <path>...
"""

import http.cookiejar
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

base, user, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
paths = sys.argv[4:]
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
if user:
    html = op.open(base + '/login').read().decode()
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html) or re.search(
        r'value="([^"]+)"[^>]*name="csrf_token"', html
    )
    data = urllib.parse.urlencode(
        {'csrf_token': token[1], 'email': f'{user}@example.com', 'password': 'password', 'remember': 'y'}
    ).encode()
    op.open(base + '/login', data)
print(
    f"{'path':52} {'status':>6} {'median':>8} {'p90':>8} {'app ms':>7} {'SQL':>4} {'SQL ms':>7} {'KB':>6}  top queries"
)
for path in paths:
    times = []
    for i in range(n + 1):
        t = time.perf_counter()
        try:
            r = op.open(base + path)
            body, status, h = r.read(), r.status, r.headers
        except urllib.error.HTTPError as e:
            body, status, h = e.read(), e.code, e.headers
        if i:
            times.append((time.perf_counter() - t) * 1000)
    times.sort()
    print(
        f"{path[:52]:52} {status:>6} {statistics.median(times):>7.1f}ms {times[int(len(times) * 0.9) - 1]:>7.1f}ms {h.get('X-Total-Ms', '-'):>7} {h.get('X-Queries', '-'):>4} {h.get('X-Query-Ms', '-'):>7} {len(body) / 1024:>6.0f}  {h.get('X-Top-Queries', '')[:90]}"
    )
