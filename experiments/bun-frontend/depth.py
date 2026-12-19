import re, os, sys
root = os.getcwd()
pat = re.compile(r"""(?:^|\n)\s*import\s+(?:[^'"]*?from\s+)?['"](\.[^'"]+)['"]|\bfrom\s+['"](\.[^'"]+)['"]""")
memo = {}
def deps(path):
    try: src = open(path).read()
    except OSError: return []
    out = []
    for m in pat.finditer(src):
        spec = m.group(1) or m.group(2)
        out.append(os.path.normpath(os.path.join(os.path.dirname(path), spec)))
    return sorted(set(out))
def depth(path, stack=()):
    if path in memo: return memo[path]
    if path in stack: return 0
    d = 1 + max([depth(p, stack + (path,)) for p in deps(path)] or [0])
    memo[path] = d
    return d
def closure(path, seen):
    if path in seen: return
    seen.add(path)
    for p in deps(path): closure(p, seen)
for e in sys.argv[1:]:
    s = set(); closure(e, s)
    print(f"{e}: depth {depth(e)}, {len(s)} modules")
