import os, sys, json
from playwright.sync_api import sync_playwright
BASE = sys.argv[1]
PATHS = sys.argv[2:]
NM = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cdn/node_modules')
CDN = {
    'https://unpkg.com/htmx.org@2.0.3': 'htmx.org/dist/htmx.min.js',
    'https://cdn.jsdelivr.net/npm/alpinejs@3.17.4/dist/module.esm.js': 'alpinejs/dist/module.esm.js',
    'https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js': 'socket.io-client/dist/socket.io.js',
    'https://cdn.jsdelivr.net/npm/sweetalert2@11': 'sweetalert2/dist/sweetalert2.all.min.js',
    'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.2/css/all.min.css': '@fortawesome/fontawesome-free/css/all.min.css',
    'https://cdnjs.cloudflare.com/ajax/libs/github-fork-ribbon-css/0.2.3/gh-fork-ribbon.min.css': 'github-fork-ribbon-css/gh-fork-ribbon.css',
}
TYPES = {'.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.ttf': 'font/ttf'}


def cdn_fulfill_data(url):
    rel = CDN.get(url)
    if rel is None and '/font-awesome/6.4.2/webfonts/' in url:
        rel = '@fortawesome/fontawesome-free/webfonts/' + url.rsplit('/', 1)[1]
    if rel is None:
        return None
    path = os.path.join(NM, rel)
    ext = os.path.splitext(path)[1] if not url.endswith('sweetalert2@11') else '.js'
    return path, TYPES.get(ext, 'text/javascript')


import base64


def cdp_fulfill(session, ev):
    found = cdn_fulfill_data(ev['request']['url'])
    if found is None:
        session.send('Fetch.failRequest', {'requestId': ev['requestId'], 'errorReason': 'BlockedByClient'})
        return
    path, ctype = found
    with open(path, 'rb') as f:
        body = base64.b64encode(f.read()).decode()
    session.send('Fetch.fulfillRequest', {'requestId': ev['requestId'], 'responseCode': 200, 'body': body,
                 'responseHeaders': [{'name': 'content-type', 'value': ctype},
                                     {'name': 'access-control-allow-origin', 'value': '*'},
                                     {'name': 'cache-control', 'value': 'public, max-age=31536000'}]})



import base64
def cdp_fulfill(session, ev):
    found = cdn_fulfill_data(ev['request']['url'])
    if found is None:
        session.send('Fetch.failRequest', {'requestId': ev['requestId'], 'errorReason': 'BlockedByClient'})
        return
    path, ctype = found
    with open(path, 'rb') as f:
        body = base64.b64encode(f.read()).decode()
    session.send('Fetch.fulfillRequest', {'requestId': ev['requestId'], 'responseCode': 200, 'body': body,
                 'responseHeaders': [{'name': 'content-type', 'value': ctype},
                                     {'name': 'access-control-allow-origin', 'value': '*'},
                                     {'name': 'cache-control', 'value': 'public, max-age=31536000'}]})


def login(page):
    page.goto(a.base + '/login')
    page.fill('input[name="email"]', f'{a.user}@example.com')
    page.fill('input[name="password"]', 'password')
    page.click('form [type="submit"]')
    page.wait_for_load_state('networkidle')
    if '/login' in page.url:
        sys.exit('login failed')


def visit(page, path):
    reqs = []
    failed = []

    def on_finished(r):
        try:
            s = r.sizes()
        except Exception:
            s = {'responseBodySize': 0, 'responseHeadersSize': 0}
        resp = r.response()
        reqs.append({
            'url': r.url, 'type': r.resource_type, 'host': urlparse(r.url).netloc,
            'status': resp.status if resp else 0,
            'body': s.get('responseBodySize', 0), 'headers': s.get('responseHeadersSize', 0),
            'cached': bool(resp and resp.from_service_worker) ,
        })

    page.on('requestfinished', on_finished)
    page.on('requestfailed', lambda r: failed.append(r.url))
    page.goto(a.base + path, wait_until='load')
    try:
        page.wait_for_load_state('networkidle', timeout=8000)
    except Exception:
        pass
    timing = page.evaluate("""() => {
        const n = performance.getEntriesByType('navigation')[0];
        const fcp = performance.getEntriesByName('first-contentful-paint')[0];
        return {ttfb: n.responseStart - n.startTime, dcl: n.domContentLoadedEventEnd - n.startTime,
                load: n.loadEventEnd - n.startTime, fcp: fcp ? fcp.startTime : null,
                html_bytes: n.transferSize, html_decoded: n.decodedBodySize,
                modules: document.querySelectorAll('script[type=module]').length,
                scripts: document.scripts.length}
    }""")
    res = page.evaluate("""() => performance.getEntriesByType('resource').map(r => ({
        url: r.name, transfer: r.transferSize, decoded: r.decodedBodySize, dur: r.duration}))""")
    page.remove_listener('requestfinished', on_finished)
    by_host = defaultdict(lambda: {'n': 0, 'body': 0})
    for r in reqs:
        h = 'first-party' if r['host'] == first_host else r['host']
        by_host[h]['n'] += 1
        by_host[h]['body'] += r['body']
    fp = [r for r in res if urlparse(r['url']).netloc == first_host]
    return {
        'timing': timing,
        'requests_total': len(reqs),
        'by_host': dict(by_host),
        'failed': failed,
        'first_party_resources': len(fp),
        'first_party_transfer': sum(r['transfer'] for r in fp),
        'first_party_decoded': sum(r['decoded'] for r in fp),
        'first_party_revalidated': sum(1 for r in fp if 0 < r['transfer'] < 600),
        'first_party_from_cache': sum(1 for r in fp if r['transfer'] == 0),
        'fp_js': sum(1 for r in fp if r['url'].split('?')[0].endswith(('.js', '.mjs'))),
    }



with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
    for user, paths in (('warden', PATHS), ('ann', ['/users/ann/characters/ada-vell/'])):
        ctx = b.new_context(viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()
        f = ctx.new_cdp_session(page)
        f.on('Fetch.requestPaused', lambda ev, f=f: cdp_fulfill(f, ev))
        f.send('Fetch.enable', {'patterns': [{'urlPattern': f'https://{h}/*'} for h in ('unpkg.com', 'cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'cairnrpg.com', 'esm.sh')]})
        errs = []
        page.on('pageerror', lambda e: errs.append('js: ' + str(e)[:160]))
        page.on('console', lambda m: errs.append('console: ' + m.text[:160]) if m.type == 'error' and 'socket.io' not in m.text and 'cairnrpg' not in m.text and 'ERR_BLOCKED_BY_CLIENT' not in m.text else None)
        page.goto(BASE + '/login'); page.fill('input[name="email"]', user + '@example.com'); page.fill('input[name="password"]', 'password'); page.click('form [type="submit"]'); page.wait_for_load_state('networkidle')
        for path in paths:
            errs.clear()
            page.goto(BASE + path); page.wait_for_load_state('networkidle'); page.wait_for_timeout(500)
            st = page.evaluate("""() => ({alpine: !!window.Alpine, htmx: !!window.htmx, xdata: document.querySelectorAll('[x-data]').length,
                xinit: [...document.querySelectorAll('[x-data]')].filter(e => e._x_dataStack).length, html: document.body.innerHTML.length})""")
            print(f"{user:6} {path:42} alpine={st['alpine']} htmx={st['htmx']} x-data {st['xinit']}/{st['xdata']} body={st['html']} errors={len(errs)}")
            for e in errs: print('        ', e)
        ctx.close()
    b.close()
