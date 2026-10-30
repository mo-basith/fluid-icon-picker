# Icon picker · design reference

**Source of truth:** the Claude Design canvas "Fluid · Icon picker", Locked page (locked 29 Oct 2026): https://claude.ai/artifact/KAoGVTWVMm8ioXyMgbajja
This folder is a copy for building and checking the page. A design change happens on the canvas first; then this folder is refreshed.

- `boards/*.png` are renders of the 11 Locked boards at 1440 × 900. Compare the page against them.
- `boards/*.dc.html` are the board source files, with exact inline values. Read them for spacing, sizes and colours. They use Fluid DS components (`Fluid.Icon`) and the canvas runtime, so they don't open on their own.
- The canvas uses Fluid Icons and Lucide stand-ins, never Myicons drawings, so these files are safe to commit.

**Change after lock (31 Oct, Nino):** the lock screen subtitle is "For the PYT design team." The p-lock board still says "For the Fluid design team".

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
- **Two passwords on one lock screen.** Admin (Nino) sees what's in Fluid Icons: dots, legend, tag and Fluid-first ranking. Team doesn't. The login is remembered per computer. Only password hashes are in the page, and the Fluid Icons list is encrypted with the admin password.
- **Sizes.** Fluid 24/20/16 (strokes 1.5/1.3/1.2) and extra 32/12 (strokes 1.8/1.0). Figma's Fluid Icons stays 24/20/16.
- **Downloads.** SVG in currentColor; PNG in neutral950 (#322F50) at 2×.
- **Copy name** copies `category/file-name`.
- **Search.** Whole words, Fluid synonyms, typos forgiven, names then tags, travel categories first, results grouped by category chips. Admin only: Fluid Icons first.
- **Keys.** / search, arrows move, Enter pick, C copy name.

## Values (this tool only, not Fluid DS)
- **Surfaces:** page #0A0A0A; cards #141414; fields and size cells #1F1F1F; borders #262626; raised and selected #2E2E2E.
- **Text:** #FAFAFA; secondary #A3A3A3; menu #D4D4D4.
- **Main button:** #FAFAFA with #0A0A0A text; copied state #D4D4D4.
- **Picked tile:** #262626 with a #FAFAFA edge. Focus is white.
- **Tags and dots:** In Fluid Icons dot #86EFAC; in-Fluid tag #86EFAC on #123A2C; filled-parts tag #FCD34D on #2A2210.
- **Error:** edge #F87171, text #FCA5A5.
- **Toast:** #FAFAFA, tick #15803D.
- **On white:** cells #FFFFFF, icon #322F50, labels #1F1F1F / #525252.
- **Type:** Manrope 500/600/700, 11–20 px.
- **Radii:** 4/6/8/10/12/16/full.
- **Layout:** header padding 16/32; panels 24 padding and gap; side menu 264 wide; detail card 440; tiles in 7 columns, 8 gap, 10 radius.

## States not drawn (the page's defaults)
- **Empty tray:** no count on the Tray button; "Your tray is empty. Add icons with + Add to tray."; Download all is off.
- **No format or size picked:** Download all is off, with "Pick at least one format and size."
- **First load:** a short loading row in the grid.
- **Password focus:** white edge.
- **Searching inside a category:** searches only that category, with "Search all icons" when nothing matches.
- **Added on the page, not drawn:**
  - the Admin or Team badge locks the page again;
  - "Remove from tray" on the picked card;
  - tiles in the tray get a white edge and a tick;
  - on phones, the categories become a dropdown, and the picked card and tray open as a bottom sheet.
