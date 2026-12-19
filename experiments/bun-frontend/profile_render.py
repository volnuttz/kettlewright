import cProfile, pstats, io, os, sys, time
sys.path.insert(0, os.getcwd())
from app import create_app
app = create_app()
c = app.test_client()
with app.app_context():
    pass
r = c.get('/login'); import re
tok = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', r.data).group(1).decode()
c.post('/login', data={'csrf_token': tok, 'email': sys.argv[1] + '@example.com', 'password': 'password'})
path = sys.argv[2]
for _ in range(5): c.get(path)
import jinja2.environment
orig = jinja2.environment.Template.render
spent = [0.0]
def timed(self, *a, **k):
    t = time.perf_counter()
    try: return orig(self, *a, **k)
    finally: spent[0] += time.perf_counter() - t
jinja2.environment.Template.render = timed
N = 40
t0 = time.perf_counter()
for _ in range(N):
    resp = c.get(path)
total = time.perf_counter() - t0
print(f"{path}: status {resp.status_code}, {len(resp.data)//1024} KB, {total/N*1000:.1f} ms/request, Jinja render {spent[0]/N*1000:.1f} ms ({spent[0]/total*100:.0f}%)")
