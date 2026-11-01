"""Measure the picker's layout in a real Google Chrome, and find which extension breaks it when something does.

    python3 scripts/chrome_probe.py URL fresh           a brand-new Chrome profile (no extensions)
    python3 scripts/chrome_probe.py URL copy            a COPY of your own Chrome profile: your extensions and settings
    python3 scripts/chrome_probe.py URL copy --bisect   ... and, if the layout is wrong, retry with each extension alone

    URL                 the site, e.g. https://fluid-icon-picker.vercel.app, or http://localhost:3100
    --size 1470x956     the window's inner size (default 1470x956, a 14-inch MacBook)
    --profile Default   which profile of Chrome to copy ("Default", "Profile 1"; chrome://version shows it)
    --headed            show the browser window
    --without ID        copy mode: leave out one extension (its id, as chrome://extensions shows it)
    --only ID           copy mode: keep only that extension

What it checks, in each of browse, search ("plane") and picked: the gaps between the search row, the count line, the
chips and the grid must be 16 px, and the grid must stay inside its card. Exit status 1 when they are not.
The team password comes from TEAM_PW or is typed at a prompt; it is never written anywhere.

"copy" is safe for your profile: it copies only settings and extensions (Preferences, Extensions, extension storage:
no cookies, passwords, history or caches) into a temporary folder, never writes to the original, and deletes the copy.
Close nothing: Chrome can be running. Needs: pip install playwright (Google Chrome itself is used, not Playwright's).

Why this exists: an extension (Color Finder, which injects normalize.css into every page) once made `main` a plain
block in the user's Chrome, so the 16 px gaps vanished. The app's CSS now scopes its element selectors under .app, and
scripts/test_picker.py adds that same stylesheet to the page. This script finds the next such culprit."""
import sys, os, re, json, getpass, shutil, tempfile, platform, argparse
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser(usage=__doc__.split('\n\n')[0].strip('\n'), add_help=True)
ap.add_argument('url'); ap.add_argument('mode', choices=['fresh', 'copy'])
ap.add_argument('--size', default='1470x956'); ap.add_argument('--profile', default='Default')
ap.add_argument('--headed', action='store_true'); ap.add_argument('--bisect', action='store_true')
ap.add_argument('--without'); ap.add_argument('--only')
opts = ap.parse_args()
URL = opts.url.rstrip('/')
W, H = map(int, opts.size.split('x'))
PW = os.environ.get('TEAM_PW') or getpass.getpass('Team password for the site (typed here, not saved): ')
HOME = os.path.expanduser('~')
CHROME_DIR = {'Darwin': HOME + '/Library/Application Support/Google/Chrome', 'Linux': HOME + '/.config/google-chrome',
              'Windows': os.environ.get('LOCALAPPDATA', '') + '/Google/Chrome/User Data'}[platform.system()]
KEEP = ['Preferences', 'Secure Preferences', 'Extensions', 'Local Extension Settings', 'Extension State', 'Extension Rules',
        'Extension Scripts', 'Sync Extension Settings', 'Managed Extension Settings', 'DNR Extension Rules']

MEASURE = """() => {
  const box = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return {t: b.top, b: b.bottom, shown: getComputedStyle(e).display !== 'none'}; };
  const seq = ['.bar', '#line', '#chips', '#gw'].filter(s => { const b = box(s); return b && b.shown; });
  const gaps = {}; for (let i = 1; i < seq.length; i++) gaps[seq[i - 1] + ' -> ' + seq[i]] = Math.round((box(seq[i]).t - box(seq[i - 1]).b) * 10) / 10;
  const main = document.querySelector('main'), cs = getComputedStyle(main), mb = main.getBoundingClientRect(), gw = document.getElementById('gw').getBoundingClientRect();
  // stylesheets other than the app's own link tags: what an extension added to the page
  const foreign = [...document.querySelectorAll('style')].map(e => e.textContent).filter(t => /(^|[}\\s,])(main|header|nav|aside|kbd|button)\\s*[{,]/.test(t)).map(t => t.slice(0, 100));
  return {gaps, display: cs.display, rowGap: cs.rowGap, gridInsideCard: gw.bottom <= mb.bottom && gw.right <= mb.right + 0.5, foreign};
}"""

def extension_names(root):
    out = {}
    base = root + '/Default/Extensions' if os.path.isdir(root + '/Default/Extensions') else root + '/Extensions'
    if not os.path.isdir(base): return out
    for ext in os.listdir(base):
        for ver in sorted(os.listdir(base + '/' + ext)):
            try:
                m = json.load(open(f'{base}/{ext}/{ver}/manifest.json', encoding='utf-8'))
                name = m.get('name', ext)
                if name.startswith('__MSG_'):
                    key = name[6:-2]
                    for loc in (m.get('default_locale', 'en'), 'en'):
                        f = f'{base}/{ext}/{ver}/_locales/{loc}/messages.json'
                        if os.path.exists(f): msgs = {k.lower(): v for k, v in json.load(open(f, encoding='utf-8')).items()}; name = msgs.get(key.lower(), {}).get('message', name); break
                out[ext] = f'{name} {m.get("version", "")}'.strip()
            except Exception: out.setdefault(ext, ext)
    return out

def run(mode, without=None, only=None):
    """Open the site in Chrome and measure. Returns (ok, lines, names)."""
    tmp = tempfile.mkdtemp(prefix='chrome-probe-')
    names = {}
    try:
        if mode == 'copy':
            src = CHROME_DIR + '/' + opts.profile
            if not os.path.isdir(src): sys.exit(f'No Chrome profile at {src} (see --profile).')
            os.makedirs(tmp + '/Default')
            shutil.copy2(CHROME_DIR + '/Local State', tmp + '/Local State')
            left_out = lambda ext: bool((without and ext == without) or (only and ext != only))
            # extension folders are named by id: leave out the ones that are not wanted, so each run copies only what it needs
            skip = lambda d, files: [f for f in files if left_out(f)] if os.path.basename(d) in ('Extensions', 'Local Extension Settings', 'Extension State') else []
            for name in KEEP:
                if os.path.isdir(f'{src}/{name}'): shutil.copytree(f'{src}/{name}', f'{tmp}/Default/{name}', symlinks=True, ignore=skip)
                elif os.path.exists(f'{src}/{name}'): shutil.copy2(f'{src}/{name}', f'{tmp}/Default/{name}')
            names = extension_names(tmp)
        with sync_playwright() as p:
            kw = dict(channel='chrome', headless=not opts.headed, viewport=None if opts.headed else {'width': W, 'height': H},
                      args=[f'--window-size={W},{H + 90}'] if opts.headed else [])
            if mode == 'copy': kw['ignore_default_args'] = ['--disable-extensions']   # let the copied profile's extensions load
            ctx = p.chromium.launch_persistent_context(tmp, **kw)
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            pg.goto(URL); pg.wait_for_selector('#pw', timeout=30000)
            pg.fill('#pw', PW); pg.click('#unlock'); pg.wait_for_function('!!window.__pickerReady', timeout=60000); pg.wait_for_timeout(800)
            ver, ok, lines = ctx.browser.version if ctx.browser else '?', True, []
            for st in ('browse', 'search', 'picked'):
                if st == 'search': pg.fill('#q', 'plane'); pg.wait_for_timeout(500)
                if st == 'picked': pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
                m = pg.evaluate(MEASURE)
                good = all(v == 16 for v in m['gaps'].values()) and m['gridInsideCard'] and m['display'] == 'flex'
                ok &= good
                lines.append(f'  {st:7} {"ok " if good else "BAD"} gaps {m["gaps"]}  main is display:{m["display"]} gap {m["rowGap"]}  grid inside its card: {m["gridInsideCard"]}'
                             + (f'\n          page styles with bare element rules: {m["foreign"]}' if m['foreign'] else ''))
            ctx.close()
        return ok, lines, names, ver
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

ok, lines, names, ver = run(opts.mode, opts.without, opts.only)
print(f'Chrome {ver}, {opts.mode} profile, {W}x{H}, {URL}' + (f', extensions loaded: {len(names)}' if opts.mode == 'copy' else ''))
print('\n'.join(lines))
if opts.mode == 'copy' and names: print('  extensions in the copy:', '; '.join(f'{n} ({i})' for i, n in sorted(names.items(), key=lambda kv: kv[1])))
if not ok and opts.mode == 'copy' and opts.bisect:
    print('\nThe layout is wrong with your extensions. Trying each one alone:')
    bad = []
    for ext, name in sorted(names.items(), key=lambda kv: kv[1]):
        o, _, _, _ = run('copy', only=ext)
        print(f'  {"fine" if o else "BREAKS"}  {name} ({ext})')
        if not o: bad.append(name)
    print('\nBreaks the layout alone:', ', '.join(bad) if bad else 'none alone (a mix of extensions, or a Chrome setting such as zoom or minimum font size)')
elif not ok:
    print('\nThe layout is wrong.' + (' Add --bisect to find the extension.' if opts.mode == 'copy' else ' With a fresh profile that is a bug in the app.'))
sys.exit(0 if ok else 1)
