# Icon picker · design reference (look A, locked 1 Nov 2026)

**Source of truth:** the Claude Design canvas "Fluid · Icon picker", Locked page: https://claude.ai/artifact/KAoGVTWVMm8ioXyMgbajja (version 1793505044 or later).
This folder is a copy for building and checking the app. A design change happens on the canvas first; then this folder is refreshed.

- `boards/*.png` are renders of the 11 Locked boards at 1440 × 900. Compare the app against them.
- `boards/*.dc.html` are the board source files, with exact inline values. They use Fluid DS components (`Fluid.Icon`) and the canvas runtime, so they don't open on their own.
- The canvas uses Fluid Icons and Lucide stand-ins, never Myicons drawings.

## What changed on 1 Nov (look A, "Quiet tiles")
- **Tiles:**
  - no box and no name; height 72; 12 px gap; 7 columns at 1440;
  - icon centred, at the chosen preview size;
  - radius 12; background and border transparent.
- **Picked, keyboard-focused or in-tray tile:** background #262626, 1 px #FAFAFA edge. A tray tile also keeps its white tick.
- **Hover:** a tile's name appears in a small tooltip, not drawn. The tooltip uses a #1F1F1F background, a #2E2E2E border, #FAFAFA 12/18 text and radius 6, placed above the tile. The name stays the button's accessible label.
- **In Fluid Icons dot (admin):** unchanged, top right of the tile.
- **Tray actions:**
  - Download all N (main);
  - below it, **Copy all names** and **Clear tray**, side by side.
- **Copy all names:**
  - Copies every tray icon's `category/file-name`, one per line, in tray order.
  - The toast reads `Copied N names`.
  - It's off when the tray is empty.
- **Tray summary line:** adds "Copy all names to build them in Fluid Icons from the Figma chat."
- **Lock screen and Wrong password:** the subtitle now reads "For the PYT design team."
- **Unchanged:** the lock screen layout, wrong password, no results, header, category menu, picked card, sizes, download menu and colours.

## Team view actions (changed 1 Nov), board 6 "Icon picked · team"
- **Main button:** **Download SVG · 24**, with a download icon. One click saves the 24 SVG in currentColor (`<file>-24.svg`) and needs no menu.
- **Second row:** **More formats ▾** (the same two-column download menu: SVG and PNG at every size, plus the zip) and **+ Add to tray**.
- **Copy name:** a quiet text button under the actions, reading "Copy name to request it for Fluid Icons". #A3A3A3, 13/18, weight 500, no box, centred. It copies `category/file-name` and shows the same toast.
- **The C key** still copies the name for everyone.
- **Admin is unchanged:** Copy name stays the main button, with Download ▾ and Add to tray below it.

## Font (changed 1 Nov): Geist and Geist Mono
- **Geist** replaces Manrope everywhere, in the same sizes and weights (500/600/700, 11–20 px).
- **Geist Mono** is used for things that are code or file names:
  - the keyboard hints (/ ↵ C);
  - the file id line at the bottom of the picked card;
  - the file names in the tray rows;
  - the icon name inside the "Copied" toast, at 13 px;
  - the tooltip name on hover (not drawn).
  The category names under them stay in Geist.
- Everything else (labels, counts, buttons, sizes) stays in Geist.

## Search count line (changed 1 Nov, later the same day)
- **One quiet line, no wrapping:** **"30 icons"** (#FAFAFA 600), then "· also baggage, suitcase" (#A3A3A3 500), both 14/20. The alias words are not bold.
- **Alias words:** show at most 3, then "+N" (e.g. "· also plane, airplane, aircraft +1"). With no alias words, show the count only.
- **Removed:** "for “query”", "Travel first" and the "Clear search" link. The × in the field and Esc clear the search.
- **Either word:** when no icon matches all the words and the list shows icons for any of them, the line reads "No icon has both words · showing either". Same style, with the count in front.
- **The line is one line high:** it cuts with "…" rather than wrapping.
- **Unchanged:** the chips row below and the empty state, which keeps its Clear search button.

| # | Board | Render | Source |
|---|---|---|---|
| 1 | Locked | boards/p-lock.png | boards/p-lock.dc.html |
| 2 | Wrong password | boards/p-lock-error.png | boards/p-lock-error.dc.html |
| 3 | Browse · admin | boards/p-browse.png | boards/p-browse.dc.html |
| 4 | Searching · admin | boards/p-search.png | boards/p-search.dc.html |
| 5 | Icon picked · admin | boards/p-picked.png | boards/p-picked.dc.html |
| 6 | Icon picked · team | boards/p-team.png | boards/p-team.dc.html |
| 7 | Download menu | boards/p-download.png | boards/p-download.dc.html |
| 8 | Name copied | boards/p-copied.png | boards/p-copied.dc.html |
| 9 | No results | boards/p-empty.png | boards/p-empty.dc.html |
| 10 | Filled parts · on white | boards/p-filled.png | boards/p-filled.dc.html |
| 11 | Tray | boards/p-tray.png | boards/p-tray.dc.html |

## Rules
- **Two passwords on one lock screen.** Admin (Nino) sees what's in Fluid Icons: dots, legend, tag and Fluid-first ranking. Team doesn't. The login is remembered per computer. Lock screen subtitle: "For the PYT design team."
- **Sizes.** Fluid 24/20/16 (strokes 1.5/1.3/1.2) and extra 32/12 (strokes 1.8/1.0).
- **Downloads.** SVG in currentColor; PNG in neutral950 (#322F50) at 2×.
- **Copy name** copies `category/file-name`.
- **Search.** Whole words, then tags, then aliases, then the start of the word being typed, then typos. Travel categories rank first; admin also gets Fluid Icons first.
- **Keys.** / search, arrows move, Enter pick, C copy name.

## Values (this tool only, not Fluid DS)
- **Surfaces:** page #0A0A0A; cards #141414; fields and size cells #1F1F1F; borders #262626; raised and selected #2E2E2E.
- **Text:** #FAFAFA; secondary #A3A3A3; menu #D4D4D4.
- **Main button:** #FAFAFA with #0A0A0A text; copied state #D4D4D4.
- **Tags and dots:** In Fluid Icons dot #86EFAC; in-Fluid tag #86EFAC on #123A2C; filled-parts tag #FCD34D on #2A2210.
- **Error:** edge #F87171, text #FCA5A5.
- **Toast:** #FAFAFA, tick #15803D.
- **On white:** cells #FFFFFF, icon #322F50, labels #1F1F1F / #525252.
- **Type:** Geist 500/600/700, 11–20 px; Geist Mono 500/600 for file names and keys.
- **Radii:** 4/6/8/10/12/16/full.
- **Layout:** header padding 16/32; panels 24 padding and gap; side menu 264 wide; detail card 440.
- **Grid:** 7 columns, 12 gap; tiles 72 high, radius 12.

## States not drawn (the app's defaults)
- **Empty tray:** no count on the Tray button; "Your tray is empty. Add icons with + Add to tray."; Download all and Copy all names are off.
- **No format or size picked:** Download all is off, with "Pick at least one format and size." Copy all names still works.
- **First load:** a short loading row in the grid.
- **Password focus:** white edge.
- **Searching inside a category:** searches only that category, with "Search all icons" when nothing matches.
- **The badge** locks the page again.
- **On phones:** the categories become a dropdown, and the picked card and tray open as a bottom sheet. Tiles keep look A, and the tooltip shows on long-press.
