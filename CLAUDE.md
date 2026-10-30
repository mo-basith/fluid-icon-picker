# Fluid icon picker

Private team tool: a static page (page/index.html) plus icon data built from the Myicons IconJar in myicons/jar. See README.md for the scripts and docs/design/README.md for the design.

## Design
- docs/design is the design reference: the boards' images (boards/*.png) and source files (boards/*.dc.html) plus the values in its README. Any visual change must match it.
- If a change isn't in the design, ask before building it.
- The design source of truth is the canvas linked in docs/design/README.md. Design changes happen there first, not in code.

## Passwords
- Never write the passwords to any file (code, config, .env, docs, commits, logs).
- They come only from the TEAM_PW and ADMIN_PW environment variables, typed by Nino in the terminal.

## Git
- Never commit myicons/ (paid content) or page/data/ (generated from it).

## Commands
Run from the repo root.
- Rebuild the icon data into page/data (expect 15,542 icons in 85 categories):
  `python3 scripts/build_data.py .`
- Rebuild page/data/lock.json. Always pass the published lock.json, so saved logins keep working:
  `python3 scripts/make_lock.py . <published lock.json>`
- Test the page (needs TEAM_PW, ADMIN_PW and page/data/lock.json; screenshots go to shots/):
  `python3 scripts/test_picker.py .`
- Run the tests after every change to the page.
