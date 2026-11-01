"""End-to-end test of the picker: builds the Next.js app, starts it, drives it in a headless browser.

    TEAM_PW=... ADMIN_PW=... python3 scripts/test_picker.py [workdir] [--no-build] [--port 3100]
    TEAM_PW=... ADMIN_PW=... python3 scripts/test_picker.py [workdir] --url https://your-app.vercel.app

Needs TEAM_PW and ADMIN_PW in the environment (typed in the terminal, never stored). Locally it also needs the
server's own settings (TEAM_SALT, TEAM_HASH, ADMIN_SALT, ADMIN_HASH, SESSION_SECRET) in .env.local or the
environment. With --url it tests an already deployed app instead: no build, no server, the same checks, plus one
that the login rate limit kicks in. Logins are paced so the suite stays under that limit itself.
Every check prints PASS or FAIL with its expected value; any FAIL (or crash) makes the run exit 1.
Screenshots go to <workdir>/shots/. The Look A screens are also compared with docs/design/boards (3, 5 and 11).

The numbers below come from data/ and from the search engine (lib/search.ts, with scripts/synonyms.json); the
search pins were taken from the engine when the alias search went in, so they catch drift, not wrongness.
Whether the search is any good is judged by scripts/search_eval.json: queries with icons that must be in the top 12.
When the icon data, the Fluid list or the synonyms change on purpose, update the pins here."""
import sys, os, re, time, json, socket, shutil, signal, zipfile, subprocess, traceback, urllib.request, collections
from playwright.sync_api import sync_playwright

import argparse
import numpy as np
from PIL import Image
ap = argparse.ArgumentParser()
ap.add_argument('workdir', nargs='?', default=os.getcwd())
ap.add_argument('--no-build', action='store_true')
ap.add_argument('--port', type=int, default=3100)
ap.add_argument('--url', help='test a deployed app instead of building and starting one')
ap.add_argument('--only', help='comma-separated sections to run: security,leaks,desktop,phone,layout,rate_limit')
ap.add_argument('--no-chrome', action='store_true', help='skip real Google Chrome in the layout test (it fails without Chrome installed)')
ap.add_argument('--check-rate-limit', action='store_true', help='also check that /api/login is rate limited (always on with --url)')
opts = ap.parse_args()
D = os.path.abspath(opts.workdir)
BUILD = not opts.no_build
PORT = opts.port
REMOTE = bool(opts.url)
ONLY = set(opts.only.split(',')) if opts.only else None
want = lambda name: ONLY is None or name in ONLY
OUT = D + '/shots'
URL = opts.url.rstrip('/') if REMOTE else f'http://127.0.0.1:{PORT}'
os.makedirs(OUT, exist_ok=True)

for name in ('TEAM_PW', 'ADMIN_PW'):
    if not os.environ.get(name):
        sys.exit(f'{name} is not set. Type it into the terminal: export {name}=...  (it is never written to a file)')
TEAM, ADMIN = os.environ['TEAM_PW'], os.environ['ADMIN_PW']
if not REMOTE and not os.path.exists(D + '/.env.local') and not all(os.environ.get(k) for k in ('TEAM_SALT', 'TEAM_HASH', 'ADMIN_SALT', 'ADMIN_HASH', 'SESSION_SECRET')):
    sys.exit('The server settings are missing: create .env.local (see .env.example) or set them in the environment.')

# ---------- expected values ----------
ICONS, CATS, FLUID_LIST, FLUID_IN_ARROWS, CHUNKS = 15542, 85, 77, 8, 27
COUNT_LINE = 'Myicons v1.35 · 15,542 icons'
WRONG_HINT = 'That’s not the team password. Ask Nino for it.'
SESSION_COOKIE = 'iconpicker_session'
# query -> (icons found, first five names as admin sees them, the first three alias words the count line shows)
SEARCH = {
    'luggage': (37, ['travel-03', 'travel-04', 'baggage-bags', 'baggage-cart', 'baggage-pin'], ['baggage', 'suitcase', 'trolley']),
    'lock': (245, ['interface-essential-188', 'shield-protected-checkmark.1', 'lock', 'lock-2', 'lock.1'], []),
    'lugage': (37, ['travel-03', 'travel-04', 'baggage-bags', 'baggage-cart', 'baggage-pin'], ['luggage', 'baggage', 'suitcase']),
    'flight seat': (92, ['seat', 'airplane-plane-big', 'airplane-sky-flight', 'plane-flight-canceled', 'plane-flight-checkmark'], ['plane', 'airplane', 'aircraft']),   # no icon has both words: the line says so after the count
    'zeppelin': (0, [], []),
    'refund': (22, ['basket-refund', 'basket-refund.1', 'recipe-refund', 'store-refund', 'buyer-bag-refund'], ['money back', 'return', 'cancel']),
    'cab': (134, ['car.2', 'taxi', 'car-taxi', 'car', 'car.1'], ['taxi', 'car']),
    'suitcase work job': (45, ['suitcase-work-job', 'suitcase-job-work-checkmark', 'suitcase-work-job-document', 'suitcase-work-job-document-group', 'suitcase-work-job-mail-group'], ['luggage', 'baggage', 'trolley']),
    'bag': (302, ['travel-03', 'baggage-bags', 'bag-shopping', 'bag-shopping-2', 'bag-shopping.1'], []),
    'plane': (58, ['airplane-plane-big', 'plane', 'plane-flight-canceled', 'plane-flight-checkmark', 'airplane-plane-insurance-right-shield'], ['airplane', 'aircraft', 'air']),
    'hotel': (76, ['single-bed.1', 'hotel', 'hotel-single-bed-add', 'hotel-booklet', 'hotel-building'], ['bed', 'room']),
    'user': (272, ['user-profile.10', 'users-07', 'users-09', 'user-1', 'user-2'], ['passenger', 'person']),
    'money back': (22, ['money-banknote-back', 'credit-card-cancel-return-arrow', 'credit-card-cancel-return-arrow-2', 'basket-refund', 'basket-refund.1'], ['refund', 'return', 'cancel']),
    'medal': (27, ['medal', 'award-medal-1', 'certificate-medal', 'certificate-medal-2', 'certificate-medal-3'], []),
}
ALSO_TOTAL = {'luggage': 3, 'lugage': 4, 'flight seat': 8, 'refund': 3, 'cab': 2, 'suitcase work job': 3, 'plane': 6, 'hotel': 2, 'user': 2, 'money back': 3}   # alias words the search used; the count line shows 3, then +N
TEAM_FIRST = {'suitcase work job': ['suitcase-work-job', 'suitcase-job-work-checkmark']}   # team has no Fluid-first ranking
TEAM_PICK = 'office-work/suitcase-work-job'
KEY_PICK = 'travel/baggage-checkmark-square'                                  # "luggage", ArrowDown, ArrowRight, Enter
PLANE_FIRST4 = ['airplane-plane-big', 'plane', 'plane-flight-canceled', 'plane-flight-checkmark']   # as admin, who sees Fluid icons first
FILLED = ('social-medias-rewards/social-medias-rewards-rating-13', 'Medal, Prize, Reward')   # the one icon in "medal" with filled parts
ALL_SIZES = [24, 20, 16, 32, 12]
_cats, _idx = json.load(open(D + '/data/cats.json')), json.load(open(D + '/data/index.json'))
SLUG = {r['f']: _cats[r['c']]['slug'] + '/' + r['f'] for r in _idx}     # file name -> category/file-name, as "Copy name" gives it

# ---------- checking ----------
FAILS, PASSES = [], 0

def check(name, actual, expected):
    global PASSES
    ok = actual == expected
    PASSES += ok
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else f'\n        expected: {expected!r}\n        actual:   {actual!r}'))
    if not ok: FAILS.append(name)

def truth(name, cond, detail=''):
    global PASSES
    PASSES += bool(cond)
    print(('PASS  ' if cond else 'FAIL  ') + name + ('' if cond else f'   {detail}'))
    if not cond: FAILS.append(name)

def section(title, fn, *a):
    print(f'\n== {title}')
    try:
        fn(*a)
    except Exception:
        traceback.print_exc()
        print(f'FAIL  {title}: crashed')
        FAILS.append(title + ' (crashed)')

# ---------- build and serve ----------
def free(port):
    with socket.socket() as s:
        return s.connect_ex(('127.0.0.1', port)) != 0

def start_server():
    if REMOTE: return None
    npx = shutil.which('npx')
    if not npx: sys.exit('npx not found: install Node.js')
    if not free(PORT): sys.exit(f'Port {PORT} is busy. Pass --port N.')
    # the server never needs the test passwords
    env = {k: v for k, v in os.environ.items() if k not in ('TEAM_PW', 'ADMIN_PW')}
    if BUILD:
        print('next build ...', flush=True)
        r = subprocess.run([npx, 'next', 'build'], cwd=D, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        open(OUT + '/build.log', 'w').write(r.stdout)
        if r.returncode:
            print(r.stdout[-3000:]); sys.exit('next build failed')
        print('build ok', flush=True)
    log = open(OUT + '/server.log', 'w')
    proc = subprocess.Popen([npx, 'next', 'start', '-p', str(PORT)], cwd=D, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(120):
        try:
            if urllib.request.urlopen(URL + '/', timeout=2).status == 200: return proc
        except Exception:
            time.sleep(0.5)
    os.killpg(proc.pid, signal.SIGTERM)
    sys.exit('next start did not come up; see shots/server.log')

# ---------- helpers ----------
errs = []

net401 = []   # the browser logs every 401 as a console error; the wrong-password try is meant to produce one
netlimit = []   # likewise for 403 and 429: the tests that fake a rate-limit answer produce them on purpose

def watch(p, tag=''):
    p.on('pageerror', lambda e: errs.append(tag + str(e)))
    def on_console(m):
        if m.type != 'error': return
        # matched on "status of NNN" only: live HTTP/2 drops the "(Unauthorized)" that follows it locally
        (net401 if 'status of 401' in m.text else netlimit if re.search(r'status of (403|429)', m.text) else errs).append(tag + m.text)
    p.on('console', on_console)

def shot(p, name):
    p.wait_for_timeout(250)
    p.screenshot(path=f'{OUT}/{name}.png')

LOGINS = []   # when each POST /api/login went out

def pace(limit=8):
    """Against a deployed app (which rate limits /api/login), wait so no more than `limit` logins go out per minute."""
    if REMOTE:
        while len([t for t in LOGINS if time.time() - t < 60]) >= limit: time.sleep(1)
    LOGINS.append(time.time())

def login(p, pw):
    pace()
    t0 = time.time()
    p.fill('#pw', pw); p.click('#unlock'); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    return round(time.time() - t0, 2)

def session_cookie(ctx):
    return next((c for c in ctx.cookies() if c['name'] == SESSION_COOKIE), None)

def found(p):
    """(count, first five names, the line) for the current search, whatever the screen shows."""
    if p.locator('#empty').is_visible():
        return 0, [], p.inner_text('#empty').replace('\n', ' | ')
    line = p.inner_text('#line')
    m = re.match(r'([\d,]+) icon', line)
    n = int(m.group(1).replace(',', '')) if m else -1
    first = [p.locator('.tile').nth(i).get_attribute('aria-label') for i in range(min(5, p.locator('.tile').count()))]
    return n, first, line.replace('\n', ' | ')

# ---------- the Figma helpers: names and SVG files must give the same icon data ----------
def run_py(script, *args, stdin=None):
    return subprocess.run([sys.executable, D + '/figma/' + script, *args], input=stdin, capture_output=True, text=True)

def figma_icons(path):
    return json.loads(re.search(r'^const ICONS = (.*);$', open(path).read(), re.M).group(1))

def figma_same(label, ref, svg_path, source):
    """names-to-figma.py on "ref" and svg-to-figma.py on the downloaded 24 SVG must write the same icon data (and the same script)."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        a, b = td + '/names.js', td + '/svg.js'
        r1 = run_py('names-to-figma.py', a, 'scratch', stdin=f'luggage = {ref}\n')
        r2 = run_py('svg-to-figma.py', D + '/figma/build-icons.template.js', b, 'scratch', f'luggage={svg_path}@{source}')
        check(f'{label}: both helpers ran', (r1.returncode, r2.returncode), (0, 0))
        if r1.returncode or r2.returncode: print(r1.stderr, r2.stderr); return
        ia, ib = figma_icons(a), figma_icons(b)
        print(f'{label}: {len(ia[0]["els"])} paths, source {ia[0]["source"]!r}')
        check(f'{label}: names-to-figma.py and svg-to-figma.py give the same icon data', ia, ib)
        check(f'{label}: and the same script', open(a).read() == open(b).read(), True)

def figma_names_errors():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out = td + '/run.js'
        r = run_py('names-to-figma.py', out, 'grid', stdin='travel/travel-03\ntravel/travel-0\nnosuchcat/x\n')
        check('names-to-figma.py stops on names that do not exist', r.returncode != 0 and not os.path.exists(out), True)
        truth('names-to-figma.py says which names, and suggests the near one', 'line 2: no icon "travel-0" in travel' in r.stderr and 'line 3: no category "nosuchcat"' in r.stderr and 'line 1' not in r.stderr, r.stderr)
        r = run_py('names-to-figma.py', out, 'grid', stdin='plain-name\n')
        truth('names-to-figma.py asks for category/file-name', r.returncode != 0 and 'category/file-name' in r.stderr, r.stderr)
        r = run_py('names-to-figma.py', out, 'grid', stdin='fluid-a = travel/travel-03\nfluid-a = travel/travel-04\n')
        truth('names-to-figma.py refuses the same Fluid name twice', r.returncode != 0 and 'used twice' in r.stderr, r.stderr)
        r = run_py('names-to-figma.py', out, 'grid', stdin='# the tray\nluggage = travel/travel-03\ntravel/travel-04\n\n')
        ics = figma_icons(out) if r.returncode == 0 else []
        check('names-to-figma.py: a Fluid name where given, the file name where not', [i['name'] for i in ics], ['luggage', 'travel-04'])

# ---------- fonts: Geist for the page, Geist Mono for names and keys ----------
def families(p, sel):
    return p.locator(sel).first.evaluate("e => getComputedStyle(e).fontFamily")

def is_mono(fam): return bool(re.search(r'mono', fam, re.I))
def is_geist(fam): return bool(re.search(r'geist', fam, re.I)) and not is_mono(fam)

def line_text(p): return re.sub(r'\s+', ' ', p.inner_text('#line')).strip()

# ---------- Look A: compare a screenshot with the design boards ----------
BOARDS = D + '/docs/design/boards'
HEX = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))

def mask(im, hexcolor): return (np.asarray(im.convert('RGB')) == HEX(hexcolor)).all(axis=2)

def runs(row, x0, x1):
    """[start, end] of each stretch of True in row[x0:x1], gaps of up to 3 px bridged (a tick or a dot inside a tile)."""
    out, start, last = [], None, None
    for x in range(x0, x1):
        if row[x]:
            if start is None: start = x
            elif x - last > 4: out.append([start, last]); start = x
            last = x
    if start is not None: out.append([start, last])
    return out

def same_runs(a, b, tol=1): return len(a) == len(b) and all(abs(p - q) <= tol for ra, rb in zip(a, b) for p, q in zip(ra, rb))

def compare_to_board(name, board, probes, iou_min=0.95):
    """The app's own colours and boxes against the board's: the page and card fills must cover the same places
    (icons and words differ, so the fills are compared, not every pixel), and each probe line must cross the same
    filled boxes: (hex colour, y, x from, x to)."""
    app, ref = Image.open(f'{OUT}/{name}.png'), Image.open(f'{BOARDS}/{board}.png')
    check(f'{name} vs {board}: same size', app.size, ref.size)
    for hx, what in (('#141414', 'cards'), ('#0A0A0A', 'page')):
        a, r = mask(app, hx), mask(ref, hx)
        a[205:880, 25:288] = False; r[205:880, 25:288] = False   # the category list: it scrolls to the picked category, the board's doesn't
        iou = (a & r).sum() / max(1, (a | r).sum())
        truth(f'{name} vs {board}: the {what} ({hx}) fill the same places (overlap {iou:.3f})', iou >= iou_min, f'{iou:.3f}')
    for hx, y, x0, x1 in probes:
        a, r = runs(mask(app, hx)[y], x0, x1), runs(mask(ref, hx)[y], x0, x1)
        check(f'{name} vs {board}: {hx} boxes along y={y}', a, a if same_runs(a, r) else r)   # within 1 px counts as the same

# ---------- 1. the server: nothing without a login ----------
DATA_ROUTES = ['/api/session', '/api/index', '/api/cats', '/api/synonyms', '/api/p/0', f'/api/p/{CHUNKS - 1}', '/api/fluid']

def security(pw, b):
    api = pw.request.new_context(base_url=URL)
    for r in DATA_ROUTES:
        check(f'logged out: GET {r} is 401', api.get(r).status, 401)
    check('logged out: GET /api/p/abc is 401', api.get('/api/p/abc').status, 401)
    for r in ['/data/index.json', '/data/cats.json', '/data/p/0.json', '/index.json', '/page/data/index.json', '/myicons/jar/META', '/scripts/fluid_list.json', '/.env.local']:
        check(f'logged out: GET {r} is 404', api.get(r).status, 404)
    page_html = api.get('/').text()
    truth('logged out: the page HTML has no icon data', 'travel-03' not in page_html and 'arrows-diagrams-12' not in page_html and 'baggage' not in page_html)
    truth('logged out: the page HTML shows the lock', 'Unlock' in page_html and 'Team password' in page_html)
    for body in ['{"password":"wrongpass"}', '{"password":""}', '{"password":"%s"}' % ('x' * 300), '{"nope":1}']:
        pace()
        r = api.post('/api/login', data=body, headers={'content-type': 'application/json'})
        check(f'POST /api/login {body[:24]}… is 401 and sets no cookie', (r.status, 'set-cookie' in r.headers), (401, False))
    pace()
    check('POST /api/login without JSON is 400', api.post('/api/login', data='password=x', headers={'content-type': 'text/plain'}).status, 400)
    check('GET /api/login is not allowed', api.get('/api/login').status, 405)
    api.dispose()

    # Playwright's API client won't send a Secure cookie over plain http (browsers do), so these checks
    # read the token out of Set-Cookie and send it back as a header.
    def login_api(password):
        pace()
        a_ = pw.request.new_context(base_url=URL)
        r = a_.post('/api/login', data=json.dumps({'password': password}), headers={'content-type': 'application/json'})
        sc = r.headers.get('set-cookie', '')
        m = re.match(SESSION_COOKIE + r'=([^;]+)', sc)
        out = (r.status, r.json().get('role'), sc, m.group(1) if m else None)
        a_.dispose()
        return out

    def with_token(token):
        return pw.request.new_context(base_url=URL, extra_http_headers={'Cookie': f'{SESSION_COOKIE}={token}'})

    # a forged or garbage cookie is the same as no cookie
    for label, value in [('garbage', 'garbage'), ('empty signature', 'admin.9999999999.abc.')]:
        c = with_token(value)
        check(f'{label} cookie: /api/index is 401', c.get('/api/index').status, 401)
        check(f'{label} cookie: /api/fluid is 401', c.get('/api/fluid').status, 401)
        c.dispose()

    # team
    status, role, sc, token = login_api(TEAM)
    check('team password: POST /api/login is 200 as team', (status, role), (200, 'team'))
    truth('team login sets the session cookie', token is not None)
    low = sc.lower()
    check('cookie is httpOnly', 'httponly' in low, True)
    check('cookie is secure', '; secure' in low, True)
    check('cookie is SameSite=Lax', 'samesite=lax' in low, True)
    check('cookie lasts a year (Max-Age)', 'max-age=31536000' in low, True)
    # the role in the cookie is signed: changing it to admin breaks the signature
    forged = with_token('.'.join(['admin'] + (token or 'x.x.x.x').split('.')[1:]))
    check('team cookie edited to say admin: /api/fluid is 401', forged.get('/api/fluid').status, 401)
    check('team cookie edited to say admin: /api/index is 401', forged.get('/api/index').status, 401)
    forged.dispose()
    t = with_token(token)
    r = t.get('/api/session'); check('team: /api/session says team', (r.status, r.json().get('role')), (200, 'team'))
    r = t.get('/api/index'); check('team: /api/index returns every icon', (r.status, len(r.json())), (200, ICONS))
    r = t.get('/api/cats'); check('team: /api/cats returns every category', (r.status, len(r.json())), (200, CATS))
    r = t.get('/api/synonyms'); check('team: /api/synonyms returns the alias groups', (r.status, len(r.json().get('groups', [])) > 40), (200, True))
    check('team: /api/p/0 is 200', t.get('/api/p/0').status, 200)
    check(f'team: /api/p/{CHUNKS - 1} (last chunk) is 200', t.get(f'/api/p/{CHUNKS - 1}').status, 200)
    check(f'team: /api/p/{CHUNKS} is 404', t.get(f'/api/p/{CHUNKS}').status, 404)
    check('team: a path in /api/p/ is not served', t.get('/api/p/..%2F..%2F.env.local').status, 404)
    check('team: /api/fluid is 401', t.get('/api/fluid').status, 401)
    # logout tells the browser to drop the cookie
    r = t.post('/api/logout'); sc = r.headers.get('set-cookie', '').lower()
    check('POST /api/logout is 200', r.status, 200)
    check('logout expires the session cookie', (sc.startswith(SESSION_COOKIE + '=;'), 'max-age=0' in sc), (True, True))
    t.dispose()

    # admin
    status, role, sc, token = login_api(ADMIN)
    check('admin password: POST /api/login is 200 as admin', (status, role), (200, 'admin'))
    a_ = with_token(token)
    r = a_.get('/api/fluid')
    check('admin: /api/fluid returns the Fluid list', (r.status, len(r.json())), (200, FLUID_LIST))
    r = a_.get('/api/index'); check('admin: /api/index is 200', r.status, 200)
    etag = r.headers.get('etag')
    truth('data is private, never shared-cached', 'private' in r.headers.get('cache-control', '') and 'public' not in r.headers.get('cache-control', ''), r.headers.get('cache-control'))
    truth('data has an ETag', bool(etag))
    check('a repeat request with the ETag is 304', a_.get('/api/index', headers={'if-none-match': etag or ''}).status, 304)
    a_.dispose()

# ---------- 2. nothing from Myicons in public/ or the client bundle ----------
def leaks():
    if not REMOTE: leaks_local()
    tracked = subprocess.run(['git', 'ls-files', 'myicons', 'page/data'], cwd=D, capture_output=True, text=True).stdout.split()
    check('git tracks nothing from myicons/ or page/data/', tracked, [])

def leaks_local():
    pub = D + '/public'
    check('public/ holds no files', sorted(os.listdir(pub)) if os.path.isdir(pub) else [], [])
    static = D + '/.next/static'
    hits = []
    for root, _, files in os.walk(static):
        for f in files:
            if f.endswith(('.js', '.css', '.json', '.html')):
                s = open(os.path.join(root, f), errors='ignore').read()
                if 'arrows-diagrams-12' in s or 'baggage-add-plus' in s or 'M0,0H24V24' in s: hits.append(f)
    check('the client bundle has no icon data', hits, [])

# ---------- 3a. search quality: the eval list ----------
def eval_queries(p):
    ev = json.load(open(D + '/scripts/search_eval.json'))
    top = ev['top']
    got = p.evaluate('([qs, n]) => qs.map(q => window.__pickerTop(q, n))', [[e['q'] for e in ev['queries']], top])
    truth('the eval list has 55 to 110 queries', 55 <= len(ev['queries']) <= 110, str(len(ev['queries'])))
    for e, g in zip(ev['queries'], got):
        missing = [m for m in e['must'] if m not in g]
        unwanted = [f for f in g[:e.get('avoid_top', top)] if any(f.startswith(a) for a in e.get('avoid', []))]
        what = ', '.join(e['must']) + (f'; none of {e["avoid"]} in the top {e.get("avoid_top", top)}' if e.get('avoid') else '')
        truth(f'search eval {e["q"]!r}: {what} in the top {top}', not missing and not unwanted, f'missing {missing}, unwanted {unwanted}; the top {top} are {g}')
    # an unfinished last word that starts an alias phrase is read as that phrase
    for part, whole in (('travel doc', 'travel document'), ('boarding pa', 'boarding pass'), ('credit ca', 'credit card')):
        a, w = p.evaluate('([a, b]) => [window.__pickerTop(a, 50), window.__pickerTop(b, 50)]', [part, whole])
        check(f'{part!r} reads as {whole!r}: the same top 50', a, w)
    check('"travel doc" is a short list, not 700 loose matches', p.evaluate("window.__pickerSearch('travel doc')") < 100, True)
    weak = ev.get('known_weak', [])
    got = p.evaluate('([qs, n]) => qs.map(q => window.__pickerTop(q, n))', [[e['q'] for e in weak], top])
    fixed = [e['q'] for e, g in zip(weak, got) if all(m in g for m in e['want'])]
    print(f'known weak (not asserted): {len(weak) - len(fixed)} of {len(weak)} still miss their wanted icons')
    for e in fixed: print(f'NOTE  known-weak query {e["q"]!r} now passes: move it into "queries" in scripts/search_eval.json')

# ---------- team view: the picked card's actions (board 6) ----------
def team_actions(p):
    """As team, 1440 x 900, with the browser's own clipboard: Download SVG · 24, More formats, Add to tray, and the quiet
    Copy name button. Looks at board 6 first (before any toast), then clicks everything."""
    p.click('#clearQ'); p.click('.cat:has-text("Office, Work")'); p.wait_for_timeout(400)
    p.locator('.tile').first.click(); p.wait_for_timeout(500); p.mouse.move(2, 2); shot(p, 'compare-6-team')
    compare_to_board('compare-6-team', 'p-team', [('#262626', 280, 330, 935), ('#FAFAFA', 494, 990, 1400), ('#1F1F1F', 548, 990, 1400)])
    pick = p.inner_text('aside .fid').split(' · ')[0]; stem = pick.split('/')[1]   # the first icon of Office, Work
    truth('team: the picked icon is in Office, Work', pick.startswith('office-work/'), pick)
    acts = p.evaluate("""() => [...document.querySelectorAll('.acts2 button')].map(b => ({act: b.dataset.act, cls: b.className, text: b.innerText.trim().replace(/\\s+/g, ' ')}))""")
    check('team: the actions are Download SVG · 24, More formats, Add to tray, Copy name to request it',
          [(a['act'], a['text']) for a in acts], [('dlsvg', 'Download SVG · 24'), ('menu', 'More formats'), ('traytoggle', 'Add to tray'), ('copy', 'Copy name to request it for Fluid Icons')])
    check('team: Download SVG · 24 is the main button, the next two are not', [a['cls'] for a in acts[:3]], ['main-btn', 'btn', 'btn'])
    truth('team: Download SVG · 24 has the download icon', p.locator('[data-act="dlsvg"] svg.ui').count() == 1)
    q = p.locator('[data-act="copy"]')
    st = q.evaluate("""e => { const c = getComputedStyle(e), b = e.getBoundingClientRect(), a = e.closest('aside').getBoundingClientRect();
        return {color: c.color, size: c.fontSize, lh: c.lineHeight, weight: c.fontWeight, bg: c.backgroundColor, border: c.borderTopWidth, h: b.height,
                off: Math.abs((b.left + b.width / 2) - (a.left + a.width / 2)), fam: c.fontFamily}; }""")
    check('team: the Copy name button is quiet: #A3A3A3, 13/18, weight 500, no box',
          (st['color'], st['size'], st['lh'], st['weight'], st['bg'], st['border']), ('rgb(163, 163, 163)', '13px', '18px', '500', 'rgba(0, 0, 0, 0)', '0px'))
    truth('team: the Copy name button is centred in the card', st['off'] <= 1, str(st['off']))
    truth('team: the Copy name button is in Geist', is_geist(st['fam']), st['fam'])
    # one click saves the 24 SVG, in currentColor, with no menu
    with p.expect_download() as dl: p.click('[data-act="dlsvg"]')
    d = dl.value; path = OUT + '/team-' + d.suggested_filename; d.save_as(path); svg = open(path).read()
    check('team: Download SVG · 24 saves <file>-24.svg', d.suggested_filename, f'{stem}-24.svg')
    truth('team: the file is the 24 px SVG in currentColor, stroke 1.5',
          svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none">') and 'stroke-width="1.5"' in svg and 'stroke="currentColor"' in svg and '#322F50' not in svg, svg[:160])
    check('team: that click opens no menu', p.locator('.menu').count(), 0)
    # More formats: the same two-column menu
    p.click('[data-act="menu"]'); p.wait_for_timeout(200)
    check('team: More formats opens the menu with 5 SVG and 5 PNG sizes plus the zip', p.locator('.menu .mi').count(), 11)
    shot(p, 'team-more-formats')
    with p.expect_download() as dl: p.click('.mi[data-dl="png"][data-s="16"]')
    check('team: a PNG from the menu is <file>-16@2x.png', dl.value.suggested_filename, f'{stem}-16@2x.png')
    p.click('[data-act="menu"]'); p.wait_for_timeout(150); p.keyboard.press('Escape'); p.wait_for_timeout(150)
    check('team: Esc closes the menu', p.locator('.menu').count(), 0)
    # Add to tray
    p.click('[data-act="traytoggle"]'); p.wait_for_timeout(150)
    check('team: Add to tray puts it in the tray', (p.inner_text('#trayBtn .count'), p.inner_text('[data-act="traytoggle"]')), ('1', 'Remove from tray'))
    p.click('[data-act="traytoggle"]'); p.wait_for_timeout(150)
    check('team: Remove from tray takes it out', (p.locator('#trayBtn .count').count(), p.inner_text('[data-act="traytoggle"]')), (0, 'Add to tray'))
    # Copy name to request it
    p.evaluate("navigator.clipboard.writeText('x')")
    p.click('[data-act="copy"]'); p.wait_for_timeout(300)
    check('team: Copy name to request it copies category/file-name', p.evaluate('navigator.clipboard.readText()'), pick)
    check('team: and shows the usual toast', re.sub(r'\s+', ' ', p.inner_text('#toast')), f'Copied {pick}')
    # the C key copies for everyone
    p.evaluate("navigator.clipboard.writeText('x')"); p.mouse.move(2, 2); p.keyboard.press('Escape'); p.wait_for_timeout(2600)
    p.locator('.tile').first.click(); p.wait_for_timeout(300); p.keyboard.press('c'); p.wait_for_timeout(300)
    check('team: the C key copies the name', (p.evaluate('navigator.clipboard.readText()'), re.sub(r'\s+', ' ', p.inner_text('#toast'))), (pick, f'Copied {pick}'))

# ---------- 3. the app on a desktop ----------
def desktop(pw, b):
    ctx = b.new_context(base_url=URL, viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL)
    p = ctx.new_page(); watch(p)
    fonts_requested = []
    p.on('request', lambda r: fonts_requested.append(r.url) if r.resource_type == 'font' else None)
    p.goto(URL); p.wait_for_selector('#pw')
    shot(p, '01-lock')
    check('lock screen subtitle', p.inner_text('.lock .sub'), 'For the PYT design team.')
    check('lock screen hint', p.inner_text('#pwHint'), 'You’ll only need it once on this computer.')
    check('lock screen focuses the password box', p.evaluate('document.activeElement.id'), 'pw')
    p.click('#eye'); check('eye button shows the password', p.get_attribute('#pw', 'type'), 'text')
    p.click('#eye'); check('eye button hides it again', p.get_attribute('#pw', 'type'), 'password')

    # blocked by the rate limit: Vercel's Firewall answers 403, the app's own host would say 429
    for code in (403, 429):
        p.route('**/api/login', lambda r, _req, code=code: r.fulfill(status=code, content_type='text/plain', body='blocked'))
        p.fill('#pw', 'wrongpass'); p.click('#unlock'); p.wait_for_function("document.getElementById('unlock').textContent==='Unlock'")
        check(f'blocked ({code}): the lock screen says to wait', p.inner_text('#pwHint'), 'Too many tries. Wait a minute and try again.')
        truth(f'blocked ({code}): the message is in the error style', p.evaluate("document.getElementById('pwBox').classList.contains('bad') && document.getElementById('pwHint').classList.contains('bad')"))
        p.unroute('**/api/login')
        p.fill('#pw', ''); p.fill('#pw', 'x')
        check(f'blocked ({code}): typing again clears the message', p.inner_text('#pwHint'), 'You’ll only need it once on this computer.')
    check('blocked: no cookie was set', session_cookie(ctx), None)
    shot(p, '01c-blocked')
    p.fill('#pw', '')
    pace()
    p.fill('#pw', 'wrongpass'); p.click('#unlock'); p.wait_for_function("document.getElementById('unlock').textContent==='Unlock'")
    print('wrong:', p.inner_text('#pwHint'))
    shot(p, '02-wrong')
    check('wrong password shows the error', p.inner_text('#pwHint'), WRONG_HINT)
    truth('wrong password turns the box red', p.evaluate("document.getElementById('pwBox').classList.contains('bad')"))
    check('wrong password sets no cookie', session_cookie(ctx), None)
    check('wrong password stays on the lock screen', p.locator('#pw').count(), 1)

    # team
    t = login(p, TEAM)
    print('team unlock+ready s', t, 'role', p.inner_text('#roleBtn'))
    truth('team unlock is quick (under 15 s)', t < 15, f'{t}s')
    check('team badge', p.inner_text('#roleBtn'), 'Team')
    p.wait_for_timeout(600)
    check('header count line', p.inner_text('#countLine'), COUNT_LINE)
    check('All icons count', p.inner_text('#allCount'), f'{ICONS:,}')
    check('category heading', p.text_content('#catCaps'), f'Categories · {CATS}')
    check('category buttons', p.locator('#navList .cat').count(), CATS)
    dots = p.locator('.tile .fd').count()
    print('dots on team view:', dots)
    check('team view shows no Fluid dots', dots, 0)
    check('team view shows no Fluid legend', p.locator('.legend').count(), 0)
    # Geist for the page, Geist Mono for the keys
    truth('the page is set in Geist', is_geist(families(p, 'body')) and is_geist(families(p, '#q')) and is_geist(families(p, '.cat')), families(p, 'body'))
    truth('the keyboard hints are in Geist Mono', all(is_mono(f) for f in p.locator('kbd').evaluate_all("els => els.map(e => getComputedStyle(e).fontFamily)")) and p.locator('kbd').count() == 3)
    loaded = p.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family)")
    truth('Geist and Geist Mono are both loaded, and no other web font', any('Mono' in f for f in loaded) and any('Mono' not in f and 'Geist' in f for f in loaded) and all('Geist' in f for f in loaded), str(loaded))
    check('the fonts come from this server (self-hosted), none from Google',
          sorted({u.split('/')[2] for u in fonts_requested}) if fonts_requested else [], [URL.split('//')[1]])
    # Look A tiles: the icon only, no box and no name
    t0 = p.locator('.tile').first
    name0 = t0.get_attribute('aria-label')
    check('tiles draw no name', (p.locator('.tile .lb').count(), t0.inner_text().strip()), (0, ''))
    truth('a tile keeps the icon’s name as its accessible label', bool(name0) and p.get_by_role('button', name=name0, exact=True).count() >= 1, str(name0))
    check('tile: 72 high, radius 12, background and border transparent',
          t0.evaluate("e => { const c = getComputedStyle(e); return [e.getBoundingClientRect().height, c.borderTopLeftRadius, c.backgroundColor, c.borderTopColor]; }"),
          [72, '12px', 'rgba(0, 0, 0, 0)', 'rgba(0, 0, 0, 0)'])
    p.mouse.move(2, 2); check('no tooltip until a tile is hovered', p.locator('.tip').count(), 0)
    t0.hover(); p.wait_for_selector('.tip')
    tip = p.locator('.tip')
    check('hover shows the icon’s name in a tooltip', tip.inner_text(), name0)
    truth('the tooltip name is in Geist Mono', is_mono(families(p, '.tip')), families(p, '.tip'))
    check('tooltip: #1F1F1F, #2E2E2E edge, #FAFAFA 12/18 text, radius 6',
          tip.evaluate("e => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.color, c.fontSize, c.lineHeight, c.borderTopLeftRadius, e.getAttribute('role')]; }"),
          ['rgb(31, 31, 31)', 'rgb(46, 46, 46)', 'rgb(250, 250, 250)', '12px', '18px', '6px', 'tooltip'])
    tb, tt = tip.bounding_box(), t0.bounding_box()
    truth('the tooltip sits above its tile, centred on it', tb['y'] + tb['height'] <= tt['y'] and tt['y'] - (tb['y'] + tb['height']) < 12
          and abs((tb['x'] + tb['width'] / 2) - (tt['x'] + tt['width'] / 2)) <= 1, f'{tb} {tt}')
    shot(p, '01b-tooltip')
    name1 = p.locator('.tile').nth(1).get_attribute('aria-label')
    p.locator('.tile').nth(1).hover(); p.wait_for_function('n => document.querySelector(".tip")?.textContent === n', arg=name1)
    check('moving to another tile shows that tile’s name', p.inner_text('.tip'), name1)
    p.mouse.move(2, 2); p.wait_for_timeout(100)
    check('the tooltip goes when the pointer leaves', p.locator('.tip').count(), 0)
    ck = session_cookie(ctx)
    truth('the login cookie is httpOnly and not readable by the page', ck and ck['httpOnly'] and SESSION_COOKIE not in p.evaluate('document.cookie'))
    check('the login cookie in the browser: secure, SameSite=Lax', (ck['secure'], ck['sameSite']), (True, 'Lax'))
    days = (ck['expires'] - time.time()) / 86400
    truth('the login cookie lasts a year', 364 <= days <= 366, f'{days:.1f} days')
    eval_queries(p)
    p.fill('#q', 'suitcase work job'); p.wait_for_timeout(300)
    n, first, line = found(p)
    check('team: "suitcase work job" finds', n, SEARCH['suitcase work job'][0])
    check('team: "suitcase work job" first tiles', first[:2], TEAM_FIRST['suitcase work job'])
    p.keyboard.press('Enter'); p.wait_for_timeout(400)
    shot(p, '03-team-picked')
    note = p.locator('aside .hint').first.inner_text()
    print('team note:', note)
    check('team note', note, '24, 20 and 16 are Fluid’s sizes. 32 and 12 are extra.')
    check('team: Enter picks the first result', p.inner_text('aside .fid').split(' · ')[0], TEAM_PICK)
    truth('team does not see Fluid Icons tags', p.locator('aside .tag', has_text='Fluid Icons').count() == 0)
    team_actions(p)
    # reload keeps the login (the cookie, not the browser's storage)
    p.reload(); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    print('after reload role:', p.inner_text('#roleBtn'))
    check('reload keeps the team login', p.inner_text('#roleBtn'), 'Team')
    # lock again: the badge logs out on the server
    p.click('#roleBtn'); p.wait_for_selector('#pw')
    check('badge locks the page again', p.locator('#pw').count(), 1)
    check('logout clears the session cookie', session_cookie(ctx), None)
    check('after logout the API says 401', ctx.request.get('/api/index').status, 401)
    p.reload(); p.wait_for_selector('#pw')
    check('after logout a reload still shows the lock', p.locator('#pw').count(), 1)

    # admin
    t = login(p, ADMIN)
    print('admin unlock+ready s', t, 'role', p.inner_text('#roleBtn'))
    check('admin badge', p.inner_text('#roleBtn'), 'Admin')
    p.wait_for_timeout(800)
    shot(p, '04-admin-browse')
    check('admin sees the Fluid legend', p.inner_text('.legend'), 'In Fluid Icons')
    p.click('.cat:has-text("Arrows, Diagrams")'); p.wait_for_timeout(600)
    dots = p.locator('.tile .fd').count()
    print('admin dots in Arrows:', dots)
    check('admin dots in Arrows, Diagrams', dots, FLUID_IN_ARROWS)
    shot(p, '05-admin-arrows')
    p.click('#allCat')
    # searches
    for q, (want_n, want_first, want_used) in SEARCH.items():
        if q in ('suitcase work job', 'bag', 'plane', 'hotel', 'user', 'money back', 'medal'): continue
        p.fill('#q', q); p.wait_for_timeout(300)
        n, first, line = found(p)
        print(f'search {q!r}:', line[:160], '| first:', first)
        check(f'search {q!r} finds', n, want_n)
        check(f'search {q!r} first five', first, want_first)
        if want_n:
            total = ALSO_TOTAL.get(q, 0)
            tail = (' · also ' + ', '.join(want_used) + (f' +{total - 3}' if total > 3 else '')) if total else ''
            check(f'search {q!r} count line: the count, then up to three alias words', line_text(p),
                  '92 icons · No icon has both words · showing either' if q == 'flight seat' else f'{want_n} icon{"" if want_n == 1 else "s"}{tail}')
        else:
            truth(f'search {q!r} shows the empty state', f'No icons match “{q}”' in line, line)
        if q == 'luggage': shot(p, '06-search-luggage')
        if q == 'zeppelin': shot(p, '07-empty')
    # the quiet count line: "N icons" then "· also a, b, c +N", one line, nothing else
    p.fill('#q', 'plane'); p.wait_for_timeout(300)
    line = p.inner_text('#line')
    truth('count line: no "for “query”", no "Travel first", no Clear search link',
          'for “' not in line and 'Travel first' not in line and p.locator('#line button, #line a').count() == 0 and 'Clear search' not in line, line)
    css = p.locator('#line .cl').evaluate("""e => { const b = e.querySelector('b'), a = e.querySelector('span'), c = getComputedStyle(e), cb = getComputedStyle(b), ca = getComputedStyle(a);
        return [cb.color, cb.fontWeight, cb.fontSize, cb.lineHeight, ca.color, ca.fontWeight, ca.fontSize, ca.lineHeight, e.getBoundingClientRect().height, c.whiteSpace, ca.textOverflow, [...e.children].map(x => x.tagName), c.columnGap]; }""")
    check('count line: count in #FAFAFA 600, alias words in #A3A3A3 500 and not bold, both 14/20, one line, ellipsis', css,
          ['rgb(250, 250, 250)', '600', '14px', '20px', 'rgb(163, 163, 163)', '500', '14px', '20px', 20, 'nowrap', 'ellipsis', ['B', 'SPAN'], '6px'])
    cut = p.locator('#line .cl').evaluate("e => { e.style.maxWidth = '120px'; const a = e.querySelector('span'); return [a.scrollWidth > a.clientWidth, e.getBoundingClientRect().height]; }")
    check('count line: too long, it is cut (not wrapped)', cut, [True, 20])
    p.fill('#q', 'plane'); p.wait_for_timeout(300)
    # unfinished words and several words
    fl = p.evaluate("() => [window.__pickerSearch('fligh'), window.__pickerSearch('flight'), window.__pickerTop('fligh').join() === window.__pickerTop('flight').join()]")
    check('"fligh" finds what "flight" finds (same count, same first twelve)', fl, [54, 54, True])
    check('a whole word does not pull in the groups of longer words: "car" is not "card"', p.evaluate("window.__pickerSearch('car')"), 769)
    p.fill('#q', 'zeppelin passport'); p.wait_for_timeout(300)
    check('two words, none together: the count, then the line says so', line_text(p), '33 icons · No icon has both words · showing either')
    check('...and the icons with either word are shown', (found(p)[0], 'passport' in [p.locator('.tile').nth(i).get_attribute('aria-label') for i in range(12)]), (33, True))
    check('"flight seat": no icon has both, 92 have either', p.evaluate("window.__pickerSearch('flight seat')"), 92)
    p.fill('#q', 'suitcase work'); p.wait_for_timeout(300)
    truth('two words with icons that have both: the usual count line', re.match(r'^\d+ icons( · also .*)?$', line_text(p)) is not None, line_text(p))
    p.fill('#q', 'qwzx'); p.wait_for_timeout(300)
    truth('the empty state keeps its Clear search button', p.locator('#empty [data-act="clearq"]').is_visible(), '')
    # timing of search alone
    ms = p.evaluate("""() => { const out={}; for (const w of ['bag','plane','hotel','lugage','user','money back']) { const t=performance.now(); const n=window.__pickerSearch(w); out[w]=[n, Math.round((performance.now()-t)*10)/10]; } return out; }""")
    print('page JS search timing ms:', ms)
    for w, (n, took) in ms.items():
        check(f'in-page search {w!r} finds', n, SEARCH[w][0])
        truth(f'in-page search {w!r} is fast (under 500 ms)', took < 500, f'{took} ms')
    # keyboard: arrow down, arrow right, Enter
    p.fill('#q', 'luggage'); p.wait_for_timeout(300)
    p.locator('#q').press('ArrowDown'); p.keyboard.press('ArrowRight'); p.wait_for_timeout(150)
    check('a keyboard-focused tile is #262626 with a 1 px #FAFAFA edge',
          p.locator('.tile.kb').evaluate("e => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.borderTopWidth]; }"), ['rgb(38, 38, 38)', 'rgb(250, 250, 250)', '1px'])
    p.keyboard.press('Enter'); p.wait_for_timeout(400)
    check('a picked tile is #262626 with a 1 px #FAFAFA edge',
          p.locator('.tile.on').first.evaluate("e => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.borderTopWidth]; }"), ['rgb(38, 38, 38)', 'rgb(250, 250, 250)', '1px'])
    fid = p.inner_text('aside .fid').split(' · ')[0]
    print('picked via keys:', p.locator('aside .head .t').inner_text(), '| tags:', p.locator('aside .tags').inner_text().replace('\n', ' / '))
    check('keys: ArrowDown, ArrowRight, Enter pick the ninth result', fid, KEY_PICK)
    truth('admin sees the Fluid Icons tag', re.search(r'In Fluid Icons as|Not in Fluid Icons yet', p.inner_text('aside .tags')) is not None)
    check('admin note', p.locator('aside .hint').first.inner_text(), 'Fluid Icons in Figma has 24, 20 and 16. 32 and 12 are for downloads.')
    shot(p, '08-admin-picked')
    p.keyboard.press('c'); p.wait_for_timeout(300)
    clip = p.evaluate('navigator.clipboard.readText()')
    print('toast:', p.inner_text('#toast'), '| clipboard:', clip)
    check('C copies category/file-name', clip, KEY_PICK)
    check('C shows the toast, the name without quotes', re.sub(r'\s+', ' ', p.inner_text('#toast')), f'Copied {KEY_PICK}')
    check('the Copy button says Copied', p.locator('[data-act="copy"]').inner_text(), 'Copied')
    check('admin keeps Copy name as the main button, with Download and Add to tray below it (no team-only buttons)',
          (p.evaluate("""[...document.querySelectorAll('.acts2 button')].map(b => b.dataset.act)"""), p.locator('.quiet').count(), p.locator('[data-act="menu"]').inner_text().strip()),
          (['copy', 'menu', 'traytoggle'], 0, 'Download'))
    check('the toast: "Copied" in Geist, the name in Geist Mono at 13 px',
          (is_geist(families(p, '#toast div')), is_mono(families(p, '#toast .nm')), p.locator('#toast .nm').evaluate("e => getComputedStyle(e).fontSize"), p.inner_text('#toast .nm')), (True, True, '13px', KEY_PICK))
    truth('the file id line on the picked card is in Geist Mono', is_mono(families(p, 'aside .fid')), families(p, 'aside .fid'))
    shot(p, '09-copied')
    # downloads
    p.click('[data-act="menu"]'); p.wait_for_timeout(200)
    shot(p, '10-download-menu')
    check('the download menu lists 5 SVG and 5 PNG sizes plus the zip', p.locator('.menu .mi').count(), 11)
    stem = KEY_PICK.split('/')[1]
    with p.expect_download() as dl: p.click('.mi[data-dl="svg"][data-s="20"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path); svg = open(path).read()
    print('svg file:', d.suggested_filename, svg[:200])
    check('svg file name', d.suggested_filename, f'{stem}-20.svg')
    truth('svg is 20 px on a 24 box, stroke 1.3 scaled to 1.56, in currentColor',
          svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none">') and 'stroke-width="1.56"' in svg and 'stroke="currentColor"' in svg and '#322F50' not in svg, svg[:160])
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="png"][data-s="24"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    from PIL import Image
    im = Image.open(path); solid = [px for px in im.getdata() if px[3] > 200]
    print('png file:', d.suggested_filename, im.size, im.mode, im.getpixel((24, 24)), 'opaque px', sum(1 for px in im.getdata() if px[3] > 0))
    check('png file name', d.suggested_filename, f'{stem}-24@2x.png')
    check('png is 2x (48 x 48) with transparency', (im.size, im.mode), ((48, 48), 'RGBA'))
    check('png is drawn in neutral950 #322F50', collections.Counter(px[:3] for px in solid).most_common(1)[0][0] if solid else None, (0x32, 0x2F, 0x50))
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="zip"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    z = zipfile.ZipFile(path); names = sorted(z.namelist())
    print('zip:', d.suggested_filename, len(names), names[:4], 'testzip', z.testzip())
    check('single-icon zip name', d.suggested_filename, f'{stem}.zip')
    want = sorted([f'svg/{stem}-{s}.svg' for s in ALL_SIZES] + [f'png/{stem}-{s}@2x.png' for s in ALL_SIZES])
    check('single-icon zip holds 10 files', names, want)
    check('single-icon zip is not corrupt', z.testzip(), None)
    p.keyboard.press('Escape')
    # Figma helpers: the 24 SVG of travel/travel-03 and its name must give the same icon data
    p.fill('#q', 'travel-03'); p.wait_for_timeout(300)
    p.locator('.tile[aria-label="travel-03"]').click(); p.wait_for_timeout(300)
    check('travel-03 is picked', p.inner_text('aside .fid').split(' · ')[0], 'travel/travel-03')
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="svg"][data-s="24"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    figma_same('travel/travel-03', 'travel/travel-03', path, p.inner_text('aside .head .c') + '/' + p.inner_text('aside .head .t'))
    figma_names_errors()
    p.keyboard.press('Escape')
    # filled parts + on white
    p.fill('#q', 'medal'); p.wait_for_timeout(300)
    has_filled = False
    for i in range(p.locator('.tile').count()):
        p.locator('.tile').nth(i).click(); p.wait_for_timeout(120)
        if 'Has filled parts' in p.locator('aside').inner_text(): has_filled = True; break
    truth('"medal" has an icon with filled parts', has_filled)
    check('that icon is the medal', (p.inner_text('aside .fid').split(' · ')[0], p.inner_text('aside .head .t')), FILLED)
    check('its footer says it has filled parts', 'has filled parts' in p.inner_text('aside .fid'), True)
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="svg"][data-s="24"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    figma_same(FILLED[0], FILLED[0], path, p.inner_text('aside .head .c') + '/' + p.inner_text('aside .head .t'))   # filled parts too
    p.click('[data-act="white"]'); p.wait_for_timeout(200)
    shot(p, '11-filled-white')
    check('On white switch is on', p.get_attribute('[data-act="white"]', 'aria-checked'), 'true')
    check('On white cells are #FFFFFF', p.evaluate("getComputedStyle(document.querySelector('.white .cell')).backgroundColor"), 'rgb(255, 255, 255)')
    check('On white note', p.locator('aside .hint').first.inner_text(), 'On white in neutral950, as Figma gets them. Solid parts stay filled.')
    p.click('[data-act="white"]')
    check('On white switch turns off', p.get_attribute('[data-act="white"]', 'aria-checked'), 'false')
    # tray
    p.fill('#q', 'plane'); p.wait_for_timeout(300)
    for i in range(4):
        p.locator('.tile').nth(i).click(); p.wait_for_timeout(100)
        p.click('[data-act="traytoggle"]'); p.wait_for_timeout(100)
    check('tray badge counts 4', p.inner_text('#trayBtn .count'), '4')
    check('four tiles carry the tick', p.locator('.tile .tk').count(), 4)
    check('an in-tray tile is #262626 with a 1 px #FAFAFA edge',
          p.locator('.tile:has(.tk)').first.evaluate("e => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.borderTopWidth]; }"), ['rgb(38, 38, 38)', 'rgb(250, 250, 250)', '1px'])
    p.reload(); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    check('the tray survives a reload', p.inner_text('#trayBtn .count'), '4')
    p.click('#trayBtn'); p.wait_for_timeout(300)
    print('tray:', p.locator('aside').inner_text().replace('\n', ' / ')[:300])
    shot(p, '12-tray')
    check('tray title', p.inner_text('aside .head .t'), 'Tray · 4 icons')
    truth('the file names in the tray rows are in Geist Mono, the categories under them in Geist', is_mono(families(p, '.trow .a')) and is_geist(families(p, '.trow .b')), f'{families(p, ".trow .a")} | {families(p, ".trow .b")}')
    check('tray rows, in the order they were added', [p.locator('.trow .a').nth(i).inner_text() for i in range(p.locator('.trow').count())], PLANE_FIRST4)
    check('tray summary', p.locator('aside .hint').inner_text(),
          'One zip with 24 files: 4 icons, SVG and PNG, at 24, 20 and 16. Copy all names to build them in Fluid Icons from the Figma chat.')
    # tray actions: Download all on top, Copy all names and Clear tray side by side below it
    box = lambda s: p.locator(s).bounding_box()
    dl_b, cp_b, cl_b = box('[data-act="zipall"]'), box('[data-act="copynames"]'), box('[data-act="cleartray"]')
    check('tray buttons', (p.inner_text('[data-act="zipall"]'), p.inner_text('[data-act="copynames"]'), p.inner_text('[data-act="cleartray"]')), ('Download all 4', 'Copy all names', 'Clear tray'))
    truth('Copy all names and Clear tray sit side by side, below Download all, at half width each',
          abs(cp_b['y'] - cl_b['y']) < 1 and cp_b['x'] < cl_b['x'] and cp_b['y'] >= dl_b['y'] + dl_b['height'] + 7
          and abs(cp_b['width'] - cl_b['width']) < 1 and abs(cl_b['x'] - (cp_b['x'] + cp_b['width']) - 8) < 1 and abs(cl_b['x'] + cl_b['width'] - (dl_b['x'] + dl_b['width'])) < 1, f'{dl_b} {cp_b} {cl_b}')
    check('Download all is the main button, the other two are not', p.evaluate("[...document.querySelectorAll('[data-act=zipall],[data-act=copynames],[data-act=cleartray]')].map(e => e.className)"), ['main-btn', 'btn', 'btn'])
    p.click('[data-act="copynames"]'); p.wait_for_timeout(300)
    clip = p.evaluate('navigator.clipboard.readText()')
    print('copy all names:', repr(clip), '| toast:', p.inner_text('#toast'))
    check('Copy all names copies category/file-name, one per line, in tray order', clip, '\n'.join(SLUG[f] for f in PLANE_FIRST4))
    check('Copy all names toast', re.sub(r'\s+', ' ', p.inner_text('#toast')), 'Copied 4 names')
    shot(p, '12b-tray-copied')
    t0 = time.time()
    with p.expect_download(timeout=60000) as dl: p.click('[data-act="zipall"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    z = zipfile.ZipFile(path); names = sorted(z.namelist())
    print('tray zip:', d.suggested_filename, len(names), names[:3], 'testzip', z.testzip(), 's', round(time.time() - t0, 2))
    check('tray zip name', d.suggested_filename, 'fluid-icons-4.zip')
    check('tray zip has 24 files', len(names), 24)
    want = sorted([f'svg/{s}/{f}-{s}.svg' for f in PLANE_FIRST4 for s in (24, 20, 16)] + [f'png/{s}/{f}-{s}@2x.png' for f in PLANE_FIRST4 for s in (24, 20, 16)])
    check('tray zip file names', names, want)
    check('tray zip is not corrupt', z.testzip(), None)
    # one icon in the tray: one name, and the toast says so in the singular
    for f in PLANE_FIRST4[1:]: p.click(f'[data-rm="{f}"]')
    p.click('[data-act="copynames"]'); p.wait_for_timeout(300)
    check('Copy all names with one icon copies that one name', p.evaluate('navigator.clipboard.readText()'), SLUG[PLANE_FIRST4[0]])
    check('Copy all names with one icon: toast', re.sub(r'\s+', ' ', p.inner_text('#toast')), 'Copied 1 name')
    # no format picked
    p.click('.pill[data-fmt="svg"]'); p.click('.pill[data-fmt="png"]'); p.wait_for_timeout(150)
    hint, off = p.locator('aside .hint').inner_text(), p.locator('[data-act="zipall"]').is_disabled()
    print('no format:', hint, '| disabled:', off)
    check('no format: hint', hint, 'Pick at least one format and size.')
    check('no format: Download all is off', off, True)
    check('no format: Copy all names still works', p.locator('[data-act="copynames"]').is_disabled(), False)
    p.click('.pill[data-fmt="svg"]'); p.click('.pill[data-fmt="png"]')
    check('formats back on: Download all works again', p.locator('[data-act="zipall"]').is_disabled(), False)
    p.click('[data-act="cleartray"]'); p.wait_for_timeout(200)
    txt = p.locator('aside').inner_text().replace('\n', ' / ')[:200]
    off = p.locator('[data-act="zipall"]').is_disabled()
    print('empty tray:', txt, '| disabled:', off)
    truth('empty tray says so', 'Your tray is empty. Add icons with + Add to tray.' in txt, txt)
    check('empty tray: hint', p.locator('aside .hint').inner_text(), 'Download all and Copy all names are off until the tray has icons.')
    check('empty tray: Download all is off', off, True)
    check('empty tray: Copy all names is off', p.locator('[data-act="copynames"]').is_disabled(), True)
    check('empty tray: no count on the Tray button', p.locator('#trayBtn .count').count(), 0)
    shot(p, '13-tray-empty')
    # search inside a category with no match
    p.click('[data-act="closetray"]')
    p.click('.cat:has-text("Astrology")'); p.fill('#q', 'plane'); p.wait_for_timeout(300)
    txt = p.inner_text('#empty').replace('\n', ' | ')
    print('in-cat empty:', txt)
    truth('searching inside a category: empty state names the category', 'No icons match “plane” in Astrology' in txt, txt)
    p.click('[data-act="searchall"]'); p.wait_for_timeout(300)
    line = p.inner_text('#line').replace('\n', ' | ')
    print('after search all:', line[:120])
    truth('"Search all icons" searches everything', line.startswith(f'{SEARCH["plane"][0]} icons'), line)
    # clearing the search
    p.click('#clearQ'); p.wait_for_timeout(300)
    check('the x in the search box clears it', (p.input_value('#q'), p.inner_text('#line').split(' · ')[0]), ('', 'All icons'))
    # Look A and Geist against the design boards 3 (browse), 5 (picked), 8 (copied) and 11 (tray), as admin at 1440 x 900
    def settle(name):
        p.wait_for_timeout(500); p.mouse.move(2, 2); shot(p, name)
    p.click('#allCat'); settle('compare-3-browse')
    compare_to_board('compare-3-browse', 'p-browse', [('#262626', 280, 330, 935)])
    p.click('.cat:has-text("Office, Work")'); p.wait_for_timeout(400)
    p.locator('.tile').first.click(); settle('compare-5-picked')
    compare_to_board('compare-5-picked', 'p-picked', [('#262626', 280, 330, 935), ('#FAFAFA', 530, 990, 1400), ('#1F1F1F', 585, 990, 1400)])
    p.keyboard.press('c'); settle('compare-8-copied')
    compare_to_board('compare-8-copied', 'p-copied', [('#262626', 280, 330, 935), ('#D4D4D4', 530, 990, 1400), ('#FAFAFA', 93, 500, 940)])
    p.click('[data-act="traytoggle"]')
    p.click('.cat:has-text("Interface, Essential")'); p.wait_for_timeout(400)
    for i in range(3):
        p.locator('.tile').nth(i).click(); p.wait_for_timeout(100); p.click('[data-act="traytoggle"]'); p.wait_for_timeout(100)
    p.click('#trayBtn'); settle('compare-11-tray')
    compare_to_board('compare-11-tray', 'p-tray', [('#262626', 280, 330, 935), ('#FAFAFA', 722, 990, 1400), ('#1F1F1F', 773, 990, 1400)])
    p.click('[data-act="cleartray"]'); p.click('[data-act="closetray"]')
    p.click('#allCat'); p.wait_for_timeout(300)
    # scroll the full grid fast
    t0 = time.time()
    for y in range(0, 200000, 20000):
        p.evaluate(f"document.getElementById('gw').scrollTop={y}"); p.wait_for_timeout(60)
    tiles = p.locator('.tile').count()
    print('scroll ok, tiles in DOM:', tiles, 's', round(time.time() - t0, 2))
    truth('the grid is virtual: only a screenful of tiles in the page', 20 < tiles < 300, f'{tiles} tiles')
    p.wait_for_timeout(800); shot(p, '14-scrolled')
    truth('scrolled tiles have drawn icons', p.locator('.tile svg path').count() > 0)
    ctx.close()

# ---------- 4. the app on a phone ----------
def phone(pw, b):
    m = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, has_touch=True)
    mp = m.new_page(); watch(mp, 'phone: ')
    mp.goto(URL); mp.wait_for_selector('#pw'); shot(mp, '15-phone-lock')
    login(mp, TEAM)
    mp.wait_for_timeout(700); shot(mp, '16-phone-browse')
    mp.fill('#q', 'plane'); mp.wait_for_timeout(500); shot(mp, '16b-phone-search')
    chips_checks(mp, 'phone 390x844 search')
    mp.fill('#q', ''); mp.mouse.move(2, 2); mp.wait_for_timeout(300)
    over = mp.evaluate('document.documentElement.scrollWidth - innerWidth')
    print('phone overflow x:', over)
    check('phone: no sideways scroll', over, 0)
    check('phone: categories become a dropdown', (mp.locator('#catSel').is_visible(), mp.locator('nav').is_visible()), (True, False))
    # long-press shows a tile's name (Look A tiles draw none); a plain tap still picks
    cdp = m.new_cdp_session(mp)
    def touch(kind, x=0, y=0): cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y}] if kind == 'touchStart' else []})
    tb = mp.locator('.tile').first.bounding_box(); tx, ty = tb['x'] + tb['width'] / 2, tb['y'] + tb['height'] / 2
    name0 = mp.locator('.tile').first.get_attribute('aria-label')
    touch('touchStart', tx, ty); mp.wait_for_timeout(250)
    check('phone: a short touch shows no tooltip yet', mp.locator('.tip').count(), 0)
    mp.wait_for_timeout(450)
    check('phone: long-press shows the icon’s name', mp.locator('.tip').count() and mp.inner_text('.tip'), name0)
    bb = mp.locator('.tip').bounding_box()
    truth('phone: the tooltip stays inside the screen', bb['x'] >= 7.5 and bb['x'] + bb['width'] <= 390 - 7.5, str(bb))
    shot(mp, '16b-phone-longpress')
    touch('touchEnd'); mp.wait_for_timeout(300)
    check('phone: lifting after a long-press does not pick the icon', mp.locator('.scrim').is_visible(), False)
    check('phone: the name stays up a moment after the finger lifts', mp.locator('.tip').count(), 1)
    mp.wait_for_timeout(2300)
    check('phone: then the tooltip goes', mp.locator('.tip').count(), 0)
    mp.touchscreen.tap(tx, ty); mp.wait_for_timeout(400)
    check('phone: a plain tap picks the icon, with no tooltip', (mp.locator('.scrim').is_visible(), mp.locator('.tip').count()), (True, 0))
    mp.click('.scrim', position={'x': 10, 'y': 10}); mp.wait_for_timeout(300)
    mp.locator('.tile').nth(2).click(); mp.wait_for_timeout(400); shot(mp, '17-phone-picked')
    box = mp.locator('aside').bounding_box()
    check('phone: the picked card is a bottom sheet', (round(box['y'] + box['height']), box['width']), (844, 390))
    check('phone: the scrim is up behind the sheet', mp.locator('.scrim').is_visible(), True)
    mp.click('.scrim', position={'x': 10, 'y': 10}); mp.wait_for_timeout(300)
    check('phone: tapping the scrim closes the sheet', mp.locator('.scrim').is_visible(), False)
    mp.click('#trayBtn'); mp.wait_for_timeout(300)
    check('phone: the tray is a bottom sheet too', round(mp.locator('aside').bounding_box()['y'] + mp.locator('aside').bounding_box()['height']), 844)
    m.close()

# ---------- 5. layout: gaps and overflow at laptop and desktop sizes ----------
LAYOUT_SIZES = [(1280, 720), (1440, 900), (1470, 956), (1920, 1080)]
# columns that fit: floor((grid width - 16 + 12) / (74 + 12)); the grid is 590 px wide at 1440 and 1470 is a little wider
LAYOUT_COLS = {1280: 5, 1440: 7, 1470: 7, 1920: 12}
ROW_PITCH = 72 + 12
MEASURE = """() => {
  const box = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return {t: b.top, b: b.bottom, l: b.left, r: b.right, shown: getComputedStyle(e).display !== 'none'}; };
  const main = document.querySelector('main'), mcs = getComputedStyle(main), mb = main.getBoundingClientRect();
  const out = {gaps: {}, panels: {}, escapes: []};
  const seq = ['.bar', '#line', '#chips', '#gw'].filter(s => { const b = box(s); return b && b.shown; });
  for (let i = 1; i < seq.length; i++) out.gaps[seq[i - 1] + ' -> ' + seq[i]] = box(seq[i]).t - box(seq[i - 1]).b;
  out.mainBottomInset = mb.bottom - box('#gw').b;           // 24 padding + 1 border
  out.mainPad = [mcs.paddingBottom, mcs.borderBottomWidth, mcs.rowGap, mcs.display, mcs.flexDirection];
  const gw = document.querySelector('#gw');
  out.gwOverflowY = getComputedStyle(gw).overflowY; out.gwClient = gw.clientHeight; out.gwScroll = gw.scrollHeight;
  out.docScroll = [document.documentElement.scrollHeight, innerHeight, document.documentElement.scrollWidth, innerWidth];
  // what is painted just inside the bottom edge of the card? the card itself, never a tile
  const hit = document.elementFromPoint((mb.left + mb.right) / 2, mb.bottom - 10);
  out.hitAtBottom = hit ? (hit.closest('.tile, .row') ? 'TILE' : hit.tagName.toLowerCase()) : null;
  // anything poking out of its panel, other than what a scroller clips
  for (const sel of ['nav', 'main', 'aside']) {
    const p = document.querySelector(sel); if (!p) continue; const pb = p.getBoundingClientRect(); const scroller = sel === 'aside' ? p : null;
    out.panels[sel] = [Math.round(pb.bottom), Math.round(pb.right)];
    p.querySelectorAll('*').forEach(e => {
      const b = e.getBoundingClientRect(); if (!b.width && !b.height) return;
      const clipper = e.parentElement && e.parentElement.closest('.gridwrap, .navlist, aside, .chipprobe');
      if (clipper && clipper !== e && p.contains(clipper) && clipper !== p) return;      // inside a scroller: clipped by it
      if (scroller && e !== p) return;
      if (b.bottom > pb.bottom + 0.5 || b.right > pb.right + 0.5) out.escapes.push(sel + ' > ' + e.tagName.toLowerCase() + '.' + (typeof e.className === 'string' ? e.className : '') + ' by ' + Math.round(Math.max(b.bottom - pb.bottom, b.right - pb.right)));
    });
  }
  // Look A tiles: 72 high, 12 apart, as many columns as fit
  const tiles = [...document.querySelectorAll('.tile')].map(e => e.getBoundingClientRect());
  if (tiles.length) {
    const r0 = tiles.filter(b => Math.abs(b.top - tiles[0].top) < 1), r1 = tiles.find(b => b.top - tiles[0].top > 1);
    const r = x => Math.round(x * 10) / 10;
    out.tiles = {cols: r0.length, heights: [...new Set(tiles.map(b => r(b.height)))], minW: r(Math.min(...r0.map(b => b.width))),
                 hgaps: [...new Set(r0.slice(1).map((b, i) => r(b.left - r0[i].right)))], vgap: r1 ? r(r1.top - tiles[0].bottom) : null, count: tiles.length};
  }
  return out;
}"""

CHIPS = """() => {
  const row = document.getElementById('chips'); if (!row || row.hidden) return null;
  const rb = row.getBoundingClientRect(), kids = [...row.children], bs = kids.map(e => e.getBoundingClientRect());
  const last = kids[kids.length - 1], lb = bs[bs.length - 1];
  return {h: rb.height, w: rb.width, tops: [...new Set(bs.map(b => Math.round(b.top)))], over: Math.max(...bs.map(b => b.right)) - rb.right,
          lastAct: last.dataset.act || null, lastText: last.textContent, groups: kids.filter(e => e.dataset.chip && e.dataset.chip !== '-1').length,
          end: lb.left - 8 - rb.left, moreW: lb.width};
}"""
FIXTURE = D + '/scripts/fixtures/extension-normalize.css'

def chips_checks(p, tag):
    """The chips stay on one line: as many as fit, then "N more" at the end of that line. Opening it may wrap."""
    c = p.evaluate(CHIPS)
    if c is None: return truth(f'{tag}: the search has category chips', False, 'no chips row')
    check(f'{tag}: the chips are one line (one chip high, every chip at the same top)', (c['h'], len(c['tops'])), (32.0, 1))
    truth(f'{tag}: no chip pokes out of the row', c['over'] <= 0.5, str(c['over']))
    truth(f'{tag}: the line ends with "N more"', c['lastAct'] == 'morechips' and re.fullmatch(r'\d+ more', c['lastText']) is not None, f'{c["lastAct"]} {c["lastText"]!r}')
    hidden = int(c['lastText'].split()[0])
    p.click('[data-act="morechips"]'); p.wait_for_timeout(250)
    o = p.evaluate("""() => { const row = document.getElementById('chips'), ks = [...row.children].filter(e => e.dataset.chip && e.dataset.chip !== '-1');
        return {groups: ks.length, widths: ks.map(e => e.getBoundingClientRect().width), fewer: !!row.querySelector('[data-act=lesschips]'), more: !!row.querySelector('[data-act=morechips]')}; }""")
    check(f'{tag}: "N more" opens every chip, with Fewer at the end', (o['groups'], o['fewer'], o['more']), (c['groups'] + hidden, True, False))
    nxt = o['widths'][c['groups']]   # the first chip that was folded away
    truth(f'{tag}: the next chip would not have fitted', c['end'] + 8 + nxt + 8 + c['moreW'] - (8 if hidden == 10 else 0) > c['w'], f'end {c["end"]} + {nxt} + more {c["moreW"]} vs {c["w"]}')
    last = p.locator('#chips [data-chip]').last
    last_cat = last.get_attribute('data-chip'); last.click(); p.wait_for_timeout(250)
    p.click('[data-act="lesschips"]'); p.wait_for_timeout(300)
    f = p.evaluate("""c => { const row = document.getElementById('chips'), e = row.querySelector('[data-chip="' + c + '"]');
        if (!e) return null; const b = e.getBoundingClientRect(), r = row.getBoundingClientRect();
        return {on: e.getAttribute('aria-pressed'), inside: b.right <= r.right + 0.5, tops: [...new Set([...row.children].map(k => Math.round(k.getBoundingClientRect().top)))].length}; }""", last_cat)
    check(f'{tag}: folded again, the chosen chip is still on the line and pressed', f, {'on': 'true', 'inside': True, 'tops': 1})
    p.click('#chips [data-chip="-1"]'); p.wait_for_timeout(250)

def layout(pw, b):
    """Every size, as the browser we ship with (Chromium) and as real Google Chrome with a fresh profile, plain and with
    an extension's normalize.css added to the page after it loads."""
    try:
        chrome = pw.chromium.launch(channel='chrome')
    except Exception as e:
        chrome = None
        truth('real Google Chrome can be launched (install it, or pass --no-chrome)', opts.no_chrome, str(e).splitlines()[0])
    runs = [('Chromium', b)] + ([(f'Chrome {chrome.version}', chrome)] if chrome else [])
    for name, br in runs:
        for inject in (False, True):
            layout_run(br, f'{name}{" + extension CSS" if inject else ""}', inject)
    if chrome: chrome.close()

def layout_run(b, label, inject):
    login_ctx = b.new_context(base_url=URL); lp = login_ctx.new_page(); lp.goto(URL); lp.wait_for_selector('#pw'); login(lp, TEAM)
    state = login_ctx.storage_state(); login_ctx.close()
    css = open(FIXTURE).read()
    for (w, h) in LAYOUT_SIZES:
        ctx = b.new_context(base_url=URL, viewport={'width': w, 'height': h}, storage_state=state); p = ctx.new_page(); watch(p, f'layout {label} {w}x{h}: ')
        p.goto(URL); p.wait_for_function('!!window.__pickerReady', timeout=30000); p.wait_for_timeout(700)
        if inject:
            p.add_style_tag(content=css); p.wait_for_timeout(200)
            probe = "(() => { const b = document.createElement('button'); document.body.appendChild(b); const lh = getComputedStyle(b).lineHeight; b.remove(); return lh; })()"
            truth(f'{label} {w}x{h}: the extension CSS is really applied (a bare button gets line-height 1.15, not "normal")', p.evaluate(probe) != 'normal', p.evaluate(probe))
        for st in ('browse', 'search', 'picked'):
            if st == 'search': p.fill('#q', 'plane'); p.wait_for_timeout(500)
            if st == 'picked': p.keyboard.press('Enter'); p.wait_for_timeout(500)
            m = p.evaluate(MEASURE); tag = f'{label} {w}x{h} {st}'
            print(f'{tag}: gaps {m["gaps"]} | inset below grid {m["mainBottomInset"]} | main {m["mainPad"]} | grid overflow-y {m["gwOverflowY"]} client {m["gwClient"]} scroll {m["gwScroll"]} | page {m["docScroll"]} | bottom edge hit {m["hitAtBottom"]} | escapes {m["escapes"]}')
            shot(p, f'layout-{label.split()[0].lower()}{"-ext" if inject else ""}-{w}x{h}-{st}')
            if st == 'search': chips_checks(p, tag)
            for k, v in m['gaps'].items(): check(f'{tag}: gap {k} is 16 px', round(v, 1), 16.0)
            check(f'{tag}: the grid ends 25 px above the card edge (24 padding + 1 border)', round(m['mainBottomInset'], 1), 25.0)
            check(f'{tag}: the grid scrolls inside the card', m['gwOverflowY'], 'auto')
            check(f'{tag}: the card, not a tile, is at the bottom edge of the card', m['hitAtBottom'] in ('main', 'div'), True)
            check(f'{tag}: no element overflows its panel', m['escapes'], [])
            tl = m['tiles']
            check(f'{tag}: tiles are 72 high with 12 px between them, both ways', (tl['heights'], tl['hgaps'], tl['vgap'] in (12.0, None)), ([72.0], [12.0], True))
            check(f'{tag}: {LAYOUT_COLS[w]} columns', tl['cols'], LAYOUT_COLS[w])
            truth(f'{tag}: a tile is at least 74 px wide', tl['minW'] >= 74, str(tl['minW']))
            if st == 'browse':
                rows_n = -(-ICONS // tl['cols'])
                check(f'{tag}: the scroll height is every row of 72 + 12, less the last gap', m['gwScroll'], rows_n * ROW_PITCH - 12)
                end = p.evaluate("""() => { const g = document.getElementById('gw'); g.scrollTop = g.scrollHeight; return new Promise(ok => setTimeout(() => {
                    const gb = g.getBoundingClientRect(), t = [...document.querySelectorAll('.tile')].map(e => e.getBoundingClientRect());
                    const last = Math.max(...t.map(b => b.top)); ok({gap: gb.bottom - Math.max(...t.map(b => b.bottom)), lastRow: t.filter(b => Math.abs(b.top - last) < 1).length, count: t.length}); g.scrollTop = 0; }, 400)); }""")
                check(f'{tag}: scrolled to the end, the last row sits flush at the bottom of the grid', (round(end['gap']), end['lastRow']), (0, ICONS - (rows_n - 1) * tl['cols']))
                truth(f'{tag}: only the rows near the window are drawn', end['count'] <= (-(-h // ROW_PITCH) + 6) * tl['cols'], str(end['count']))
            check(f'{tag}: the page itself does not scroll', (m['docScroll'][0] <= m['docScroll'][1], m['docScroll'][2] <= m['docScroll'][3]), (True, True))
            if st == 'browse': truth(f'{tag}: the grid has more rows than fit (it scrolls)', m['gwScroll'] > m['gwClient'], f'{m["gwScroll"]} vs {m["gwClient"]}')
        ctx.close()

# ---------- 6. the login rate limit ----------
def rate_limit(pw, b):
    """About 10 login attempts a minute per IP. Runs last: it leaves this IP blocked for the rest of the minute."""
    while any(time.time() - t < 61 for t in LOGINS): time.sleep(1)   # let the earlier logins age out of the window
    api = pw.request.new_context(base_url=URL)
    statuses = []
    for _ in range(14):
        statuses.append(api.post('/api/login', data=json.dumps({'password': 'wrongpass'}), headers={'content-type': 'application/json'}).status)
        LOGINS.append(time.time())
    print('login statuses:', statuses)
    LIMITED = (403, 429)   # Vercel's Firewall deny answers 403; a 429 would be the same thing
    limited = [x in LIMITED for x in statuses]
    truth('rapid wrong logins start getting limited (403 or 429)', any(limited), str(statuses))
    first = limited.index(True) if any(limited) else -1
    truth('the first ~10 attempts in a minute are let through (401), the rest are limited', 9 <= first <= 12 and set(statuses[:first]) == {401} and all(limited[first:]), str(statuses))
    check('while limited, a correct-format request to a data route is still 401, not limited', api.get('/api/index').status, 401)
    api.dispose()

# ---------- run ----------
server = start_server()
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        if want('security'): section('server: every data route needs the login', security, pw, b)
        if want('leaks'): section('nothing from Myicons in public/ or the client bundle, or in git', leaks)
        if want('desktop'): section('desktop', desktop, pw, b)
        if want('phone'): section('phone', phone, pw, b)
        if want('layout'): section('layout: gaps and overflow at four sizes', layout, pw, b)
        if (REMOTE or opts.check_rate_limit) and want('rate_limit'): section('login rate limit', rate_limit, pw, b)
        print('\n== console and page errors')
        print('errors:', errs)
        check('no console or page errors', errs, [])
        if want('desktop'):
            check('the only 401s the browser logged are the one wrong password', (len(net401), all('status of 401' in m for m in net401)), (1, True))
            check('the only 403/429s the browser logged are the two faked rate-limit answers', len(netlimit), 2)
        b.close()
finally:
    if server:
        try: os.killpg(server.pid, signal.SIGTERM)
        except Exception: pass

print(f'\n{PASSES} passed, {len(FAILS)} failed')
if FAILS:
    print('FAILED:'); [print('  -', f) for f in FAILS]
    sys.exit(1)
