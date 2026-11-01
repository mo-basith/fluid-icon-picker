"""Turn icon names into a ready use_figma script for Fluid Icons: no SVG files, nothing to read into the chat.

    python3 figma/names-to-figma.py out.js scratch|grid [names.txt]      (names from stdin when there is no file, or "-")

The names are the lines the picker's "Copy all names" button puts on the clipboard, one icon per line:
    travel/travel-03                       the Fluid Icons name is the file name, travel-03
    luggage = travel/travel-03             the Fluid Icons name is luggage
Blank lines and lines starting with # are skipped. Each name is looked up in data/index.json and the drawing in
data/p/*.json (the same cleaned paths the SVG downloads hold), and the Myicons source for the description is filled
in from the icon's category and display name ("Travel/Baggage"). The result is the same run.js that
svg-to-figma.py writes, built from figma/build-icons.template.js. A name that does not exist stops the run with a
message and writes nothing.
    --template FILE   a different template (default: build-icons.template.js beside this script)
    --data DIR        a different data folder (default: ../data from this script)"""
import sys, os, json, difflib

HERE = os.path.dirname(os.path.abspath(__file__))


def parse(argv):
    args, opts = [], {'--template': os.path.join(HERE, 'build-icons.template.js'), '--data': os.path.join(HERE, '..', 'data')}
    it = iter(argv)
    for a in it:
        if a in opts:
            try: opts[a] = next(it)
            except StopIteration: sys.exit(f'{a} needs a value')
        elif a.startswith('--'): sys.exit(f'unknown option {a}\n\n{__doc__}')
        else: args.append(a)
    if len(args) < 2 or args[1] not in ('scratch', 'grid') or len(args) > 3: sys.exit(__doc__)
    return args, opts


def read_lines(src):
    return (sys.stdin if src in (None, '-') else open(src)).read().splitlines()


def main():
    (out, target, *src), opts = parse(sys.argv[1:])
    data = os.path.abspath(opts['--data'])
    cats = json.load(open(os.path.join(data, 'cats.json')))
    rows = json.load(open(os.path.join(data, 'index.json')))
    by_slug = {c['slug']: c for c in cats}
    by_key = {(cats[r['c']]['slug'], r['f']): r for r in rows}

    wanted, problems = [], []
    for no, raw in enumerate(read_lines(src[0] if src else None), 1):
        line = raw.strip()
        if not line or line.startswith('#'): continue
        fluid, _, ref = line.rpartition('=')
        fluid, ref = fluid.strip(), ref.strip()
        if '/' not in ref:
            problems.append(f'line {no}: "{ref}" is not category/file-name (as Copy all names gives it, e.g. travel/travel-03)'); continue
        slug, file = ref.split('/', 1)
        row = by_key.get((slug, file))
        if not row:
            if slug not in by_slug:
                near = difflib.get_close_matches(slug, by_slug, 1)
                problems.append(f'line {no}: no category "{slug}"' + (f' (did you mean "{near[0]}"?)' if near else ''))
            else:
                files = [f for (s, f) in by_key if s == slug]
                near = [f for f in files if f.startswith(file)][:1] or difflib.get_close_matches(file, files, 1)
                problems.append(f'line {no}: no icon "{file}" in {slug}' + (f' (did you mean {slug}/{near[0]}?)' if near else ''))
            continue
        if '=' in line and not fluid:
            problems.append(f'line {no}: nothing before the "=" (write: fluid-name = category/file-name)'); continue
        wanted.append((fluid or file, row))
    if problems: sys.exit('Nothing written.\n' + '\n'.join(problems))
    if not wanted: sys.exit('No names given. One per line, e.g. travel/travel-03 or luggage = travel/travel-03.')
    names = [n for n, _ in wanted]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup: sys.exit('Nothing written.\nThe same Fluid Icons name is used twice: ' + ', '.join(dup))

    chunks, icons = {}, []
    for name, row in wanted:
        k = row['k']
        if k not in chunks: chunks[k] = json.load(open(os.path.join(data, 'p', f'{k}.json')))
        els = chunks[k].get(row['f'])
        if not els: sys.exit(f'Nothing written.\n{cats[row["c"]]["slug"]}/{row["f"]} has no drawing in data/p/{k}.json (rebuild the data).')
        icons.append({'name': name, 'source': f'{cats[row["c"]]["name"]}/{row["n"]}', 'els': els})

    code = open(opts['--template']).read().replace('__ICONS__', json.dumps(icons)).replace('__TARGET__', target)
    open(out, 'w').write(code)
    print(f'{out}: {len(icons)} icon(s), {len(code)} chars, target {target}')
    for i in icons: print(' ', i['name'], len(i['els']), 'paths', ''.join(sorted(set(e[0] for e in i['els']))), '|', i['source'])


if __name__ == '__main__':
    main()
