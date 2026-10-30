"""Clean every Myicons SVG into compact path data + a search index for the picker page.
Output (in OUT, default <workdir>/page/data): index.json (one row per icon), cats.json, p/<n>.json (paths per category)."""
import sys, os, re, json, gzip
from svgelements import SVG, Path, Shape, Move, Line, CubicBezier, QuadraticBezier, Arc, Close

D = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else D + '/page/data'
JAR = D + '/myicons/jar'
os.makedirs(OUT + '/p', exist_ok=True)
meta = json.load(gzip.open(JAR + '/META'))
sets, groups = meta['sets'], meta['groups']


def chain(pid):
    out = []
    while pid:
        n = sets.get(pid) or groups.get(pid)
        if not n:
            break
        out.append(n['name'])
        pid = n.get('parent')
    out = list(reversed(out))
    return out[1:]  # drop the top "Myicons v1.35" group


def num(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.')
    if s in ('-0', ''):
        s = '0'
    return s.replace('0.', '.', 1) if s.startswith('0.') else (s.replace('-0.', '-.', 1) if s.startswith('-0.') else s)


def ser(path):
    out = []
    cur = None
    start = None
    def rel(p):
        return num(p.x - cur.x) + ',' + num(p.y - cur.y)
    for s in path.segments():
        if isinstance(s, Move):
            if cur is None:
                out.append('M' + num(s.end.x) + ',' + num(s.end.y))
            else:
                out.append('m' + rel(s.end))
            cur = s.end; start = s.end
        elif isinstance(s, Close):
            out.append('z'); cur = start
        elif isinstance(s, Line):
            out.append('l' + rel(s.end)); cur = s.end
        elif isinstance(s, CubicBezier):
            out.append('c' + rel(s.control1) + ' ' + rel(s.control2) + ' ' + rel(s.end)); cur = s.end
        elif isinstance(s, QuadraticBezier):
            out.append('q' + rel(s.control) + ' ' + rel(s.end)); cur = s.end
        elif isinstance(s, Arc):
            rx, ry = s.rx, s.ry
            sweep = 1 if s.sweep > 0 else 0
            large = 1 if abs(s.sweep) > 3.14159265 else 0
            rot = s.get_rotation().as_degrees if hasattr(s, 'get_rotation') else 0
            if rel(s.end) in ('0,0', '-0,0', '0,-0') or abs(s.sweep) > 3.0:
                # near-full circles (dots): rounding would collapse the arc, so write it as curves
                for c in s.as_cubic_curves():
                    out.append('c' + rel(c.control1) + ' ' + rel(c.control2) + ' ' + rel(c.end)); cur = c.end
                continue
            out.append('a' + num(rx) + ',' + num(ry) + ' ' + num(rot) + ' ' + str(large) + ' ' + str(sweep) + ' ' + rel(s.end)); cur = s.end
    return ''.join(out)


def is_frame(d):
    return d in ('M0,0L24,0L24,24L0,24L0,0Z', 'M24,0L24,24L0,24L0,0Z', 'M0,0L24,0L24,24L0,24Z')


cats, rows, paths_by_cat = [], [], {}
cat_id = {}
bad = []
for iid, it in meta['items'].items():
    ch = chain(it['parent'])
    cname = ' / '.join(ch) if ch else 'Other'
    if cname not in cat_id:
        cat_id[cname] = len(cats)
        cats.append(cname)
    f = it['file']
    try:
        svg = SVG.parse(JAR + '/icons/' + f, reify=True)
    except Exception as e:
        bad.append(f)
        continue
    els = []
    for el in svg.elements():
        if not isinstance(el, Shape):
            continue
        st = el.stroke is not None and el.stroke.value is not None and str(el.stroke) != 'none'
        fi = el.fill is not None and el.fill.value is not None and str(el.fill) != 'none'
        if not st and not fi:
            continue
        p = Path(el)
        p.reify()
        d = ser(p)
        bb = p.bbox()
        if not d or (bb and bb[0] <= 0.01 and bb[1] <= 0.01 and bb[2] >= 23.99 and bb[3] >= 23.99 and not st):
            continue
        kind = 'b' if (st and fi) else ('s' if st else 'f')
        els.append(kind + d)
    if not els:
        bad.append(f)
        continue
    stem = f[:-4]
    tags = [t.strip().lower() for t in re.split(r'[,;]', it.get('tags') or '') if t.strip()]
    filled = any(e[0] in 'fb' for e in els)
    rows.append({'f': stem, 'n': (it.get('name') or stem).strip(), 'c': cat_id[cname], 't': tags, 'x': 1 if filled else 0})
    paths_by_cat.setdefault(cat_id[cname], {})[stem] = els

# category slugs for "Copy name"
def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

cat_rows = [{'id': i, 'name': c, 'slug': slug(c.split(' / ')[-1]) if ' / ' in c else slug(c), 'count': 0} for i, c in enumerate(cats)]
for r in rows:
    cat_rows[r['c']]['count'] += 1
json.dump(cat_rows, open(OUT + '/cats.json', 'w'), separators=(',', ':'))
json.dump(rows, open(OUT + '/index.json', 'w'), separators=(',', ':'))
tot = 0
rows.sort(key=lambda r: (r['c'], r['f']))
chunk, k, size = {}, 0, 0
for r in rows:
    els = paths_by_cat[r['c']][r['f']]
    chunk[r['f']] = els; r['k'] = k
    size += sum(len(e) for e in els)
    if size > 220000:
        open(f'{OUT}/p/{k}.json', 'w').write(json.dumps(chunk, separators=(',', ':'))); tot += size
        chunk, k, size = {}, k + 1, 0
if chunk:
    open(f'{OUT}/p/{k}.json', 'w').write(json.dumps(chunk, separators=(',', ':'))); tot += size
print('chunks', k + 1)
json.dump(rows, open(OUT + '/index.json', 'w'), separators=(',', ':'))
print('icons', len(rows), 'cats', len(cats), 'bad', len(bad), bad[:5])
print('index bytes', os.path.getsize(OUT + '/index.json'), 'paths bytes', tot)
