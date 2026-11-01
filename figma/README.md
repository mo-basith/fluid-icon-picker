# Building Fluid Icons from the picker

`build-icons.template.js` is the Figma plugin-API script (for `use_figma`) that builds a Fluid Icons set (Size=24/20/16, strokes 1.5/1.3/1.2, colour bound to neutral950) from cleaned Myicons paths. Two helpers fill it in and write a ready `run.js`. Both take the same target:

- `scratch`: builds on a new page "Scratch · SVG build test", next to the published sets for comparison.
- `grid`: appends the sets to the "Icon grid" frame on the Icons page (a real build; ask Nino first).

Paste the contents of `run.js` into `use_figma`. Nothing needs reading into the chat.

## 1. From names (the quick way)
In the picker, add the icons to the tray and press **Copy all names**. Each line is `category/file-name`. Save them (or pipe them in), optionally giving a Fluid Icons name before an `=`:

```
luggage = travel/travel-03
travel/travel-04
```

```bash
python3 figma/names-to-figma.py run.js scratch names.txt
pbpaste | python3 figma/names-to-figma.py run.js grid
```

- With no Fluid name, the file name is used (`travel-04`).
- The drawing comes from `data/index.json` and `data/p/*.json`; the description's source ("Travel/Baggage") comes from the icon's category and display name.
- A name that doesn't exist stops the run, names the line and suggests the nearest icon, and writes nothing. The same Fluid name twice does too.
- Blank lines and lines starting with `#` are skipped.

## 2. From SVG files
Download an icon's SVG from the picker (any size; the 24 is best, all sizes share the 24 box), then:

```bash
python3 figma/svg-to-figma.py figma/build-icons.template.js run.js scratch luggage=travel-03-24.svg@"Travel/Baggage"
```

Each item is `fluid-name=file.svg@"Category/Myicons name"`; the part after `@` is the source in the description (as on the picker card).

Both ways give the same icon data for the same icon: `scripts/test_picker.py` builds `travel/travel-03` and a filled-parts icon both ways from the downloaded 24 SVG and compares the results.
