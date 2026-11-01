# Fluid icon picker · source (31 Oct 2026)

Private team tool. A Next.js app (App Router, TypeScript) to deploy on Vercel.
Not included: the Myicons IconJar export (`myicons/`, paid content, gitignored). The icon data built from it is in `data/`.

## Layout
- `app/`: the page (`page.tsx`, `layout.tsx`, `globals.css`) and the API routes. `/api/login` and `/api/logout` set and clear a signed cookie; `/api/session`, `/api/index`, `/api/cats`, `/api/synonyms`, `/api/p/[k]` and `/api/fluid` return data, and answer 401 without the cookie. `/api/fluid` (the Fluid Icons list) is for the admin cookie only.
- `components/`: the picker, ported from `page/index.html` (lock screen, grid, picked card, tray, download menu).
- `lib/`: search, files (SVG, PNG, zip), the signed session, and server data access.
- `data/`: `index.json`, `cats.json` and `p/*.json`. Served only through the API, never from `public/`.
- `scripts/build_data.py [workdir] [out]`: cleans the IconJar SVGs (unzipped to `<workdir>/myicons/jar`) into `data/` (out defaults to `<workdir>/data`).
- `scripts/synonyms.json`: alias groups for the search, built by `scripts/build_synonyms.py` (WordNet draft + curated travel and UI sets, minus a deny list; a group may name lead words that rank with name hits).
- `scripts/search_eval.json`: queries with the icons that must be in their top 12; asserted by the tests.
- `scripts/fluid_list.json`: Myicons file → Fluid Icons name (admin only; keep it private).
- `scripts/test_picker.py`: builds, starts the app and tests it end to end in a headless browser. With `--url` it tests a deployed app.
- `scripts/chrome_probe.py`: measures the layout in real Google Chrome, fresh or with a copy of your own profile, and finds the extension that breaks it (`--bisect`). `scripts/fixtures/extension-normalize.css` is the stylesheet the layout test injects.
- `scripts/set_admin_password.py`: sets a new admin password (from `ADMIN_PW`) in `.env.local` and Vercel, printing nothing secret.
- `scripts/fill_icons.py`, `figma/`: filled versions from line icons; building Fluid Icons sets from the picker's copied names (`figma/names-to-figma.py`) or SVG downloads (`figma/svg-to-figma.py`); see `figma/README.md`.
- `docs/design/`: the design reference (boards and values).
- `page/`: the old static page, kept as the reference until Vercel works. `scripts/make_lock.py` makes its `lock.json`.

## Run it
```
npm install
cp .env.example .env.local        # then fill in the values (see below)
npm run dev                       # or: npm run build && npm start
```

## Environment variables
Names only here. Values live in `.env.local` (gitignored) and in Vercel's settings.

| Name | What |
|---|---|
| `TEAM_SALT`, `TEAM_HASH` | Team password: base64 salt and PBKDF2-SHA256 hash (210,000 rounds, 32 bytes) |
| `ADMIN_SALT`, `ADMIN_HASH` | The same for the admin password |
| `SESSION_SECRET` | Random string (32+ bytes) that signs the login cookie |

## Deploy
Vercel, project `fluid-icon-picker`, Git integration on `mo-basith/fluid-icon-picker`: a push to `main` deploys to production. Set the five variables above for Production. Add a Vercel Firewall rate-limit rule on `POST /api/login` (10 per minute per IP).

Passwords are never stored in files. The tests read them from `TEAM_PW` and `ADMIN_PW`, typed in the terminal.
