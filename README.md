# Fluid icon picker · source (31 Oct 2026)

Private team tool, published as a Claude artifact (https://claude.ai/artifact/7xR8izkBqefyU9heF9oK72).
Not included: the Myicons IconJar export and the generated icon data, which is paid content. Rebuild the data from the IconJar file.

- page/index.html: the whole page, plain HTML, CSS and JS with no build step. It reads data/ beside it.
- scripts/build_data.py <workdir> [out]: cleans the IconJar SVGs (unzipped to <workdir>/myicons/jar) into data/index.json, data/cats.json and data/p/*.json (out defaults to <workdir>/page/data).
- scripts/make_lock.py <workdir> [old lock.json]: writes data/lock.json from the TEAM_PW and ADMIN_PW environment variables, with hashes only and the Fluid list encrypted. Pass the published lock.json to keep saved logins working.
- scripts/fluid_list.json: Myicons file → Fluid Icons name (the admin-only list, unencrypted; keep it private).
- scripts/test_picker.py: headless-browser test (passwords, search, downloads, tray, phone).
- scripts/fill_icons.py: makes filled versions from line icons.
- figma/: build Fluid Icons sets from picker SVG downloads (see claude/figma-ds/icon-build/README.md in the Project).

Passwords are never stored in these files.
