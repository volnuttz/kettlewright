import cProfile, pstats, os, re, sys
sys.path.insert(0, os.getcwd())
from app import create_app
app = create_app(); c = app.test_client()
user, path = sys.argv[1], sys.argv[2]
tok = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', c.get('/login').data).group(1).decode()
c.post('/login', data={'csrf_token': tok, 'email': f'{user}@example.com', 'password': 'password'})
for _ in range(5): c.get(path)
pr = cProfile.Profile(); pr.enable()
N = 20
for _ in range(N): c.get(path)
pr.disable()
st = pstats.Stats(pr)
total = sum(v[2] for v in st.stats.values())  # tottime sum
rows = []
for (fn, line, name), (cc, nc, tt, ct, callers) in st.stats.items():
    if any(k in fn for k in sys.argv[3].split(',')):
        rows.append((ct / N * 1000, nc / N, f"{fn.split('site-packages/')[-1].replace(os.getcwd() + '/', '')}:{line} {name}"))
for ct, nc, label in sorted(rows, reverse=True)[:int(os.environ.get('TOPN', 25))]:
    print(f"{ct:7.2f} ms  {nc:7.0f} calls  {label}")
