"""Turn icon-picker SVG downloads into a ready use_figma script for Fluid Icons (no need to read the SVGs into the chat).
usage: python3 svg-to-figma.py build-icons.template.js out.js scratch|grid  name=file.svg@"Category/Myicons name" ...
  name   the Fluid Icons name (e.g. luggage)
  file   any size of the icon downloaded from the picker (the 24 is best; all sizes share the 24 box)
  after @ the Myicons source for the description (category / name, as on the picker card)"""
import sys, re, json
tpl, out, target, *items = sys.argv[1:]
icons = []
for it in items:
    name, rest = it.split('=', 1)
    path, source = (rest.split('@', 1) + [''])[:2]
    svg = open(path).read()
    els = []
    for tag in re.findall(r'<path\b[^>]*>', svg):
        d = re.search(r'\sd="([^"]+)"', tag).group(1)
        fill = re.search(r'\sfill="([^"]+)"', tag)
        has_fill = bool(fill) and fill.group(1) != 'none'
        has_stroke = bool(re.search(r'\sstroke="(?!none)[^"]+"', tag))
        els.append(('b' if has_fill and has_stroke else 'f' if has_fill else 's') + d)
    if not els: sys.exit(f'no paths in {path}')
    icons.append({'name': name, 'source': source or 'Myicons', 'els': els})
code = open(tpl).read().replace('__ICONS__', json.dumps(icons)).replace('__TARGET__', target)
open(out, 'w').write(code)
print(f'{out}: {len(icons)} icon(s), {len(code)} chars, target {target}')
for i in icons: print(' ', i['name'], len(i['els']), 'paths', ''.join(sorted(set(e[0] for e in i['els']))))
