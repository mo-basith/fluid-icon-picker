import sys, os, time, json, threading, http.server, functools, zipfile, io
from playwright.sync_api import sync_playwright

D = sys.argv[1]
ROOT = D + '/picker'
OUT = D + '/shots'
os.makedirs(OUT, exist_ok=True)
TEAM, ADMIN = os.environ['TEAM_PW'], os.environ['ADMIN_PW']

class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = 'http://127.0.0.1:8765/page.html'
# the published page is wrapped in a skeleton; mimic it locally
body = open(ROOT + '/index.html').read()
open(ROOT + '/page.html', 'w').write('<!doctype html><html><head><meta charset=utf8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover"></head><body>' + body + '</body></html>')

errs = []
def shot(p, name):
    p.wait_for_timeout(250)
    p.screenshot(path=f'{OUT}/{name}.png')

with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'])
    p = ctx.new_page()
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.on('console', lambda m: m.type == 'error' and errs.append(m.text))
    p.goto(URL); p.wait_for_selector('#pw')
    shot(p, '01-lock')
    p.fill('#pw', 'wrongpass'); p.click('#unlock'); p.wait_for_function("document.getElementById('unlock').textContent==='Unlock'")
    print('wrong:', p.inner_text('#pwHint'))
    shot(p, '02-wrong')
    # team
    t0 = time.time()
    p.fill('#pw', TEAM); p.click('#unlock'); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    print('team unlock+ready s', round(time.time() - t0, 2), 'role', p.inner_text('#roleBtn'))
    p.wait_for_timeout(600)
    print('dots on team view:', p.locator('.tile .fd').count())
    # pick suitcase via search
    p.fill('#q', 'suitcase work job'); p.wait_for_timeout(300)
    p.keyboard.press('Enter'); p.wait_for_timeout(400)
    shot(p, '03-team-picked')
    print('team note:', p.locator('aside .hint').first.inner_text())
    # reload keeps team
    p.reload(); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    print('after reload role:', p.inner_text('#roleBtn'))
    # lock again and log in as admin
    p.click('#roleBtn'); p.wait_for_selector('#pw')
    t0 = time.time()
    p.fill('#pw', ADMIN); p.click('#unlock'); p.wait_for_function('!!window.__pickerReady', timeout=30000)
    print('admin unlock+ready s', round(time.time() - t0, 2), 'role', p.inner_text('#roleBtn'))
    p.wait_for_timeout(800)
    shot(p, '04-admin-browse')
    # category with fluid icons
    p.click('.cat:has-text("Arrows, Diagrams")'); p.wait_for_timeout(600)
    print('admin dots in Arrows:', p.locator('.tile .fd').count())
    shot(p, '05-admin-arrows')
    p.click('#allCat')
    # searches
    for q in ['luggage', 'lock', 'lugage', 'flight seat', 'zeppelin', 'refund', 'cab']:
        t0 = time.time()
        p.fill('#q', q); p.wait_for_timeout(250)
        line = p.inner_text('#line') if p.locator('#line').inner_text() else p.inner_text('#empty')
        first = [p.locator('.tile .lb').nth(i).inner_text() for i in range(min(5, p.locator('.tile').count()))]
        print(f'search {q!r}:', line.replace('\n', ' | ')[:160], '| first:', first)
        if q == 'luggage': shot(p, '06-search-luggage')
        if q == 'zeppelin': shot(p, '07-empty')
    # timing of search alone
    ms = p.evaluate("""() => { const out={}; for (const w of ['bag','plane','hotel','lugage','user','money back']) { const t=performance.now(); const n=window.__pickerSearch(w); out[w]=[n, Math.round((performance.now()-t)*10)/10]; } return out; }""")
    p.fill('#q', 'luggage'); p.wait_for_timeout(300)
    # keyboard: arrow right twice then Enter
    p.locator('#q').press('ArrowDown'); p.keyboard.press('ArrowRight'); p.keyboard.press('Enter'); p.wait_for_timeout(400)
    print('picked via keys:', p.locator('aside .head .t').inner_text(), '| tags:', p.locator('aside .tags').inner_text().replace('\n', ' / '))
    shot(p, '08-admin-picked')
    p.keyboard.press('c'); p.wait_for_timeout(300)
    print('toast:', p.inner_text('#toast'), '| clipboard:', p.evaluate('navigator.clipboard.readText()'))
    shot(p, '09-copied')
    # downloads
    p.click('[data-act="menu"]'); p.wait_for_timeout(200)
    shot(p, '10-download-menu')
    with p.expect_download() as dl: p.click('.mi[data-dl="svg"][data-s="20"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    print('svg file:', d.suggested_filename, open(path).read()[:200])
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="png"][data-s="24"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    from PIL import Image
    im = Image.open(path); print('png file:', d.suggested_filename, im.size, im.mode, im.getpixel((24, 24)), 'opaque px', sum(1 for px in im.getdata() if px[3] > 0))
    p.click('[data-act="menu"]'); p.wait_for_timeout(150)
    with p.expect_download() as dl: p.click('.mi[data-dl="zip"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    z = zipfile.ZipFile(path); print('zip:', d.suggested_filename, len(z.namelist()), z.namelist()[:4], 'testzip', z.testzip())
    # filled parts + on white: find an icon with x=1
    p.fill('#q', 'medal'); p.wait_for_timeout(300)
    stem = p.evaluate("() => { const r = window.__rows; return null }")
    n = p.locator('.tile').count()
    for i in range(n):
        p.locator('.tile').nth(i).click(); p.wait_for_timeout(120)
        if 'Has filled parts' in p.locator('aside').inner_text(): break
    p.click('[data-act="white"]'); p.wait_for_timeout(200)
    shot(p, '11-filled-white')
    p.click('[data-act="white"]')
    # tray
    p.fill('#q', 'plane'); p.wait_for_timeout(300)
    for i in range(4):
        p.locator('.tile').nth(i).click(); p.wait_for_timeout(100)
        p.click('[data-act="traytoggle"]'); p.wait_for_timeout(100)
    p.click('#trayBtn'); p.wait_for_timeout(300)
    print('tray:', p.locator('aside').inner_text().replace('\n', ' / ')[:300])
    shot(p, '12-tray')
    t0 = time.time()
    with p.expect_download(timeout=60000) as dl: p.click('[data-act="zipall"]')
    d = dl.value; path = OUT + '/' + d.suggested_filename; d.save_as(path)
    z = zipfile.ZipFile(path); print('tray zip:', d.suggested_filename, len(z.namelist()), z.namelist()[:3], 'testzip', z.testzip(), 's', round(time.time() - t0, 2))
    # no format picked
    p.click('.pill[data-fmt="svg"]'); p.click('.pill[data-fmt="png"]'); p.wait_for_timeout(150)
    print('no format:', p.locator('aside .hint').inner_text(), '| disabled:', p.locator('[data-act="zipall"]').is_disabled())
    p.click('.pill[data-fmt="svg"]'); p.click('.pill[data-fmt="png"]')
    p.click('[data-act="cleartray"]'); p.wait_for_timeout(200)
    print('empty tray:', p.locator('aside').inner_text().replace('\n', ' / ')[:200], '| disabled:', p.locator('[data-act="zipall"]').is_disabled())
    shot(p, '13-tray-empty')
    # search inside a category with no match
    p.click('[data-act="closetray"]')
    p.click('.cat:has-text("Astrology")'); p.fill('#q', 'plane'); p.wait_for_timeout(300)
    print('in-cat empty:', p.inner_text('#empty').replace('\n', ' | '))
    p.click('[data-act="searchall"]'); p.wait_for_timeout(300)
    print('after search all:', p.inner_text('#line').replace('\n', ' | ')[:120])
    # scroll the full grid fast
    p.fill('#q', ''); p.wait_for_timeout(300)
    t0 = time.time()
    for y in range(0, 200000, 20000):
        p.evaluate(f"document.getElementById('gw').scrollTop={y}"); p.wait_for_timeout(60)
    print('scroll ok, tiles in DOM:', p.locator('.tile').count(), 's', round(time.time() - t0, 2))
    p.wait_for_timeout(800); shot(p, '14-scrolled')
    # phone
    m = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
    mp = m.new_page(); mp.on('pageerror', lambda e: errs.append('m:' + str(e)))
    mp.goto(URL); mp.wait_for_selector('#pw'); shot(mp, '15-phone-lock')
    mp.fill('#pw', TEAM); mp.click('#unlock'); mp.wait_for_function('!!window.__pickerReady', timeout=30000)
    mp.wait_for_timeout(700); shot(mp, '16-phone-browse')
    print('phone overflow x:', mp.evaluate('document.documentElement.scrollWidth - innerWidth'))
    mp.locator('.tile').nth(2).click(); mp.wait_for_timeout(400); shot(mp, '17-phone-picked')
    print('page JS search timing ms (5 searches):', ms)
    print('errors:', errs)
    b.close()
srv.shutdown()
