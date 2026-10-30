"""Make filled versions of line icons (24 box) for Fluid Icons review.
Filled = silhouette of the line drawing (outer shapes, holes filled) minus the inner lines as cut-out gaps.
Each size uses its own Fluid stroke so gaps and edges match the line icon at that size."""
import sys, re, json, io, os
from svgelements import SVG, Path, Move, Close, Shape
from shapely.geometry import LineString, Polygon, MultiPolygon, GeometryCollection
from shapely.ops import unary_union

STROKE24 = {24: 1.5, 20: 1.3 * 24 / 20, 16: 1.2 * 24 / 16}  # stroke in 24-box units


def subpaths_from_d(d):
    p = Path(d)
    return subpaths_from_path(p)


def subpaths_from_path(p):
    out, cur, closed = [], [], False
    for seg in p.segments():
        if isinstance(seg, Move):
            if len(cur) > 1:
                out.append((cur, closed))
            cur, closed = [(seg.end.x, seg.end.y)], False
            continue
        if isinstance(seg, Close):
            closed = True
            if cur and seg.end is not None:
                cur.append((seg.end.x, seg.end.y))
            continue
        n = max(2, int(seg.length(error=1e-3) * 8) + 2) if hasattr(seg, 'length') else 8
        for i in range(1, n + 1):
            pt = seg.point(i / n)
            cur.append((pt.x, pt.y))
    if len(cur) > 1:
        out.append((cur, closed))
    fixed = []
    for pts, cl in out:
        if len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 0.05 and abs(pts[0][1] - pts[-1][1]) < 0.05:
            cl = True
        fixed.append((pts, cl))
    return fixed


def subpaths_from_svg_file(path):
    svg = SVG.parse(path, reify=True)
    subs = []
    for el in svg.elements():
        if isinstance(el, Shape):
            p = Path(el)
            p.reify()
            subs += subpaths_from_path(p)
    # drop the invisible 24x24 frame some Myicons files carry
    return [s for s in subs if not (len(s[0]) >= 4 and _is_frame(s[0]))]


def _is_frame(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs) <= 0.01 and min(ys) <= 0.01 and max(xs) >= 23.99 and max(ys) >= 23.99


def polys(g):
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, (MultiPolygon, GeometryCollection)):
        return [x for x in g.geoms if isinstance(x, Polygon)]
    return []


def fill(subs, w):
    strokes = [LineString(pts).buffer(w / 2, cap_style=1, join_style=1, resolution=16) for pts, _ in subs]
    closed = [Polygon(pts).buffer(0) for pts, cl in subs if cl and len(pts) > 3]
    sil = unary_union(strokes + closed)
    # fill the big inner area of each shape; keep small openings (a bag's handle loop) open
    solid_parts = []
    for p in polys(sil):
        outer = Polygon(p.exterior)
        keep = [h for h in p.interiors if Polygon(h).area < 0.15 * outer.area]
        solid_parts.append(Polygon(p.exterior, keep))
    solid = unary_union(solid_parts)
    edge = solid.boundary
    inner = []
    for (pts, _), st in zip(subs, strokes):
        ls = LineString(pts)
        n = 40
        near = sum(1 for i in range(n + 1) if ls.interpolate(i / n, normalized=True).distance(edge) <= w * 0.75)
        if near / (n + 1) < 0.6:
            inner.append(st)
    out = solid.difference(unary_union(inner)) if inner else solid
    return out.buffer(0), len(inner)


def to_d(g):
    parts = []
    for p in polys(g):
        p = p.simplify(0.01)
        for ring in [p.exterior] + list(p.interiors):
            c = list(ring.coords)
            parts.append('M' + ' L'.join(f'{x:.3f} {y:.3f}' for x, y in c[:-1]) + 'Z')
    return ' '.join(parts)


if __name__ == '__main__':
    spec = json.load(open(sys.argv[1]))  # [{name, d? | file?}]
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    report = []
    for it in spec:
        subs = subpaths_from_d(it['d']) if 'd' in it else subpaths_from_svg_file(it['file'])
        res = {'name': it['name'], 'source': it.get('source', ''), 'line_d': it.get('d', ''), 'line_file': it.get('file', '')}
        for size, w in STROKE24.items():
            g, k = fill(subs, w)
            res[f'filled_{size}'] = to_d(g)
            res['knockouts'] = k
        res['subpaths'] = len(subs)
        report.append(res)
        print(it['name'], 'subpaths', len(subs), 'cut-outs', res['knockouts'])
    json.dump(report, open(os.path.join(out_dir, 'filled.json'), 'w'))
