# Fluid icon picker

Private team tool: a Next.js app (App Router, TypeScript) for Vercel. The password check and all icon data are on the server. Icon data is built from the Myicons IconJar in myicons/jar. See README.md for the layout and docs/design/README.md for the design.

`page/` is the old static page (data in the browser, checked by encryption). It stays untouched as the visual and behavioural reference until the Vercel deploy works. Don't build on it.

## Design
- docs/design is the design reference: the boards' images (boards/*.png) and source files (boards/*.dc.html) plus the values in its README. Any visual change must match it.
- If a change isn't in the design, ask before building it.
- The design source of truth is the canvas linked in docs/design/README.md. Design changes happen there first, not in code.

## Passwords and secrets
- Never write the team or admin password to any file (code, config, .env*, docs, tests, commits, logs).
- The passwords come only from the TEAM_PW and ADMIN_PW environment variables, typed by Nino in the terminal. The tests need them; the server never does.
- The server checks them against salted PBKDF2 hashes from environment variables: TEAM_SALT, TEAM_HASH, ADMIN_SALT, ADMIN_HASH, plus SESSION_SECRET (random, signs the login cookie). Real values live in `.env.local` (gitignored) and in Vercel's settings. `.env.example` lists the names only.
- Never commit `.env.local` or any file with real values. Changing a hash or SESSION_SECRET logs people out; that's expected.
- `page/data/lock.json` belongs to the old reference page. Don't regenerate it and don't commit it. Its admin hash is out of date once the admin password changes; that's fine.
- Never print, log or save env var values. Don't run `vercel env pull` (it writes secrets to a file). Set Vercel env vars by passing the value on stdin (`vercel env add NAME production --sensitive`), never on the command line.
- To change the admin password: Nino types `export ADMIN_PW=...` in the terminal, then runs `python3 scripts/set_admin_password.py`. It updates `.env.local` and Vercel Production together and prints no values.

## Data and git
- `data/` (index.json, cats.json, p/*.json) is built from myicons/ and IS committed. It lives outside `public/` on purpose.
- Never commit `myicons/` (the paid IconJar) or `page/data/`.
- Nothing from Myicons may be in `public/` or reachable without a login. Icon data is served only by the API routes under `app/api/`, each of which checks the signed cookie and returns 401 without it. The Fluid list (`scripts/fluid_list.json`) goes to the admin cookie only; a team cookie gets 401.
- A new API route that returns icon data must call `deny()` from `lib/auth.ts` first, and needs a logged-out 401 check in `scripts/test_picker.py`.

## Search
- `lib/search.ts` is the engine. A word matches, best first: (1) whole word in the name, (2) whole word in the tags, (3) an alias (a group's lead words are the exception, below), (4) the start of the word being typed (3+ letters, the last word only), (5) a typo (and its aliases). Plurals count. Within a tier a small bonus (always under 2) puts plain, file-name matches first. Keep that ordering; the weights are in `W` and `BONUS`.
- An unfinished last word that completes to an alias word ("fligh") also brings that word's group, ranked like a typo's aliases; a whole word ("car") does not pull in the groups of longer words ("card").
- An unfinished last word that starts an alias phrase is read as that phrase: "travel doc" is "travel document", "boarding pa" is "boarding pass", "credit ca" is "credit card" (`completion()` in `lib/search.ts`; two or three words, the last at least 2 letters).
- Several words: icons with every word (every part; a phrase alias counts as one) come first. Under 12 of them (`LOOSE_BELOW`), icons with some of the words follow, the more words the better, then the usual tiers. When none has every word the count line says "No icon has both words · showing either".
- The count line while searching is one quiet line: "N icons" then "· also a, b, c +N" (three alias words at most), cut with an ellipsis, never wrapped. No query echo, no "Travel first", no Clear search link (the × and Esc clear; the empty state has its own button).
- A group can name one or two **lead** words (`L(words, lead)` in `scripts/build_synonyms.py`): icons whose file name holds a lead word rank with the whole-word name hits (tier 1) for any other word of the group, just behind an icon called exactly that word. A lead word searched for pulls in no other lead, and phrases ("map pin") skip leads. Use it so the plain icon (`timer`, `pencil`, `pin`) is not buried under hundreds of longer names.
- Aliases are `scripts/synonyms.json`, groups of words that mean the same thing. It is generated: edit `CURATED`, `CURATED_UI` and `DENY` in `scripts/build_synonyms.py`, run `python3 scripts/build_synonyms.py .` (needs `pip install nltk`), and read the printed summary. Never edit the JSON by hand (each group is `{"words": [...], "lead": [...]}`). Remove any pair that would mislead (add it to `DENY`). It is served by `/api/synonyms` behind the login.
- Search quality is judged by `scripts/search_eval.json`: queries with icons that must be in the top 12 (asserted), plus `known_weak` (listed, not asserted). When you change the engine or the synonyms, run the tests; if a known-weak query starts passing, move it up. Don't loosen a must-list to make a failure go away: fix the cause or move the query to `known_weak` with a note.

## Layout
- Fonts: Geist (page) and Geist Mono (keyboard hints, the file id line, tray file names, the toast's icon name at 13 px, the tooltip name), from the `geist` npm package through `next/font`, self-hosted; nothing loads from Google. Names are `--font-geist-sans` and `--font-geist-mono`.
- Extensions: the Chrome extension "Color Finder" (2.1) injects normalize.css into every page; its bare `main { display: block }` used to beat our `main { display: flex }` (same specificity, later in the page), so the 16 px gaps vanished and the grid spilled out of its card. Our element selectors are therefore scoped under `.app` (`.app main`, `.app>header`, `.app nav`, `.app aside`, `.app kbd`; `html body`, `body button/input/select`). Never add a bare element selector to `app/globals.css`: put a class or `.app` in front. The layout test runs every size in Chromium and in real Google Chrome (fresh profile; `--no-chrome` skips it, otherwise it fails when Chrome is missing), each plain and with `scripts/fixtures/extension-normalize.css` added after load, and requires the same 16 px gaps and the grid inside its card.
- Finding the next culprit: `python3 scripts/chrome_probe.py <url> copy --bisect` opens the site in real Chrome with a copy of your own profile (settings and extensions only, never the original, deleted afterwards), measures the gaps, and if they are wrong retries with each extension alone. `fresh` uses a brand-new profile. The password comes from `TEAM_PW` or a prompt.
- Category chips (while searching all icons) are one line: as many as fit, then "N more" at the end of that line (`components/Chips.tsx` measures an invisible copy). "N more" opens every chip and may wrap; "Fewer" folds it back, and a chosen chip stays visible. Tested at the four sizes and on a phone.
- Picked card, team (docs/design "Team view actions"): main **Download SVG · 24** (one click, `<file>-24.svg`, currentColor); under it **More formats** and **Add to tray**; then the quiet text button **Copy name to request it for Fluid Icons** (`.quiet`). Admin is unchanged: Copy name is the main button. The C key copies for everyone.
- Look A (locked 1 Nov, docs/design): tiles draw the icon only, 72 high, 12 px gap, radius 12, transparent until picked, keyboard-focused or in the tray (#262626, 1 px #FAFAFA). The name is the button's `aria-label` and shows in a tooltip on hover (long-press on touch). `Grid.tsx` derives its row pitch (72 + 12) and column count (tiles at least 74 wide, so 7 at 1440) from the same constants; change them there and in the layout test together. The test compares browse, picked and tray with boards 3, 5 and 11.
- Panels (nav, main, aside) must clip what scrolls: the grid scrolls inside its card and nothing pokes out. The gaps between the search row, the count line, the chips and the grid are 16 px. The test checks both at 1280×720, 1440×900, 1470×956 and 1920×1080 (`--only layout` runs just that).

## Deployment (Vercel)
- Project `fluid-icon-picker` on the personal scope `ba517hs-projects` (the CLI is logged in as `ba517h`), linked to GitHub `mo-basith/fluid-icon-picker` with Git integration. **A push to `main` deploys to production**, so only push when Nino asks.
- Production env vars (sensitive): TEAM_SALT, TEAM_HASH, ADMIN_SALT, ADMIN_HASH, SESSION_SECRET. The production SESSION_SECRET differs from the local one. Preview deployments get none and sit behind Vercel's Standard Protection; production uses the app's own login.
- Rate limit: a Vercel Firewall custom rule, "Rate limit login": `POST /api/login`, 10 requests per 60 s per IP, then denied (Vercel Firewall answers 403, not 429). It lives in the Vercel project, not in the repo.
- Test the live site: `python3 scripts/test_picker.py . --url https://<production-url>` (same checks, plus the rate limit; it paces its own logins and leaves the test IP blocked for up to a minute).

## Commands
Run from the repo root.
- Rebuild the icon data into `data/` (expect 15,542 icons in 85 categories): `python3 scripts/build_data.py .`
- Develop: `npm run dev`. Type-check: `npm run typecheck`.
- Test: `python3 scripts/test_picker.py .` builds with `next build`, starts `next start`, and drives it in headless Chromium. Needs TEAM_PW and ADMIN_PW in the environment, plus `.env.local`. Pass `--no-build` to reuse the last build. Screenshots go to `shots/`.
- **Run the tests after every change to the app** (components, lib, app/, data, config), and report the result. Every check is an assertion with an expected value and any failure makes the run exit 1.
- If the icon data or the Fluid list changes on purpose, update the expected numbers at the top of `scripts/test_picker.py` (icon and category counts, search results, Fluid counts) in the same commit.
