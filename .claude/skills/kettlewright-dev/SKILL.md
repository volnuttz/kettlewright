---
name: kettlewright-dev
description: Run and look at the Kettlewright Flask app locally (yochaigal/kettlewright or a fork) with a seeded database, logged-in browser checks, phone and dark-mode screenshots and a smoke test for console errors or horizontal overflow. Use in the kettlewright repo when asked to run or start the app, check a UI change in a browser, reproduce a bug by hand, or take screenshots (also before and after shots for a PR).
---

# Kettlewright: local dev site

Everything persistent lives in `~/.cache/kettlewright-dev/`, not the scratchpad, so it survives between sessions:
`venv/` (shared with kettlewright-test) and `site/` (`dev.sqlite`, `server.log`, `pid`).
Scripts are in `.claude/skills/kettlewright-dev/scripts/` (fork only). Run them from the repo root.

Don't make a venv per session (or `uv sync` into the repo's `.venv`): `scripts/venv.sh` prints the shared
venv path and reinstalls only when the dependencies change. On branches with `uv.lock` it runs
`uv sync --frozen` into it (dev group included: pytest, ruff, mypy; Python from `.python-version`, as CI),
using the `uv` on PATH or a private copy in `~/.cache/kettlewright-dev/uv/`. Older branches with only
`requirements.txt` get pip, as before. Either way it adds playwright for screenshots.

## Start the site

```bash
D=.claude/skills/kettlewright-dev/scripts
$D/devsite.sh start     # migrate, seed if empty, flask --debug in the background on :8000
$D/devsite.sh reset     # new database and seed (after a migration change or messy manual testing)
$D/devsite.sh status | log | stop | restart
```

`start` compiles translations, runs `flask db upgrade`, seeds and waits until `/login` answers.
`flask --debug` reloads Python and templates on save, and SCSS is rebuilt on each request in debug mode,
so don't restart after edits. Do restart after changing `.env`-style config or adding a migration
(`reset` if the seed data has to change). `KW_PORT=8001` runs a second site, for example `main` next to a branch.

Seed data (`scripts/seed.py`), password `password` for everyone:
- `warden@example.com` owns campaign 1 **Twin Lakes** (CAS-1 added, plus an empty module **Homebrew**),
  with parties **The Lamplighters** (`/users/warden/parties/twin-lakes/`) and **The Ferrymen**,
  campaign 2 **Old Roads**, and **Loose Ends**, a party without a campaign.
- `cara@example.com` has nothing yet (no characters, parties or campaigns), for empty pages.
- `ann@example.com` plays **Ada Vell** (`/users/ann/characters/ada-vell/`); `bob@example.com` plays **Brann Holt**.
  Both are in The Lamplighters.

The seed prints every URL. When a feature needs more data, add it to `seed.py` so the next session gets it too.
Don't keep it in a one-off script. `LOCAL_FEATURE_ACCESS=1` is set, so features limited to test users are on.

## Look at pages: screenshots and a smoke test

```bash
V=$($D/venv.sh)
$V/bin/python -I $D/shoot.py --out "$OUT" /campaigns/ /campaigns/1/            # as warden, 1280x900
$V/bin/python -I $D/shoot.py --user ann --phone --dark --out "$OUT" /users/ann/characters/ada-vell/
```

- `--phone` is 390x844 touch at 2x. `--dark` turns on the site's own switch (localStorage `darkMode`,
  which puts `body.dark-mode` on the page). `--full` takes the whole page, and `--element .navbar` takes one element (use it for PR crops, not `sips`). `--user ''` stays logged out.
- Each page gets a status line. `FAIL` means a JS error, a failed request, HTTP >= 400 or **horizontal overflow**
  (the page is wider than the viewport, the most common mobile bug here). The exit code is 1 if any page failed.
- Files are named `<path-slug>[-m][-dark].png`. **Open them with Read and look.** A clean run doesn't mean the layout is right.
- Known noise, already filtered: `flask run` can't open a Socket.IO WebSocket ("Invalid frame header"),
  so live updates fall back to polling. Live features still work, just a little slower.

For interactions (open a dialog, drag, type, hover), write a short Playwright script next to the screenshots
and base it on `shoot.py`: log in, `goto`, act, screenshot. Prefer stable ids and classes from the
templates over text, because the UI is translated. Check several users at once with separate browser contexts
(Warden in one, a player in another) when the feature crosses roles, such as reveals, party items or rolls.

Quick HTTP checks without a browser: log in with curl. Take `csrf_token` from `/login` into a cookie jar,
then POST `email` and `password`. Form posts need that page's `csrf_token` too.

## Before and after screenshots

Take "before" shots from the base branch with the same paths and flags. Either stash or check out `main`
while the site runs (it reloads), or start a second site on `main` in a worktree with `KW_PORT=8001`.
Then switch back. Keep the pairs in one folder in the scratchpad. kettlewright-pr explains how to host them.

## Performance: timings, memory and behavior snapshots

For performance work, measure before and after on the seeded database, and prove the pages are unchanged.

```bash
$D/bench.sh                       # 20 runs of the main pages, production-like (gunicorn, gevent, WORKERS=1)
$D/bench.sh 50 /tools/ /campaigns/1/          # chosen pages; GUNICORN_ARGS=--preload WORKERS=2 to compare setups
PYTHONPATH=. $V/bin/python $D/snapshot.py record before-<topic>     # before changing anything (about 2.5 minutes)
PYTHONPATH=. $V/bin/python $D/snapshot.py compare before-<topic>    # after each change: must say "0 differ"
```
- bench.sh serves the app through `wsgi_measure.py`, which adds `X-Queries`, `X-Query-Ms`, `X-Total-Ms` and
  `X-Top-Queries` headers: a query repeated dozens of times in the top column is an N+1 loop. It prints the
  median and p90 per page, then each gunicorn process's RSS and PSS (PSS counts shared pages once).
- snapshot.py crawls about 1,100 pages (each seeded user; the Warden also in Spanish and German) on a fresh copy
  of the dev database, twice, and masks lines that differed between the runs. Saved in
  `~/.cache/kettlewright-dev/snapshots/`. It ignores CSRF tokens and query strings on `/static/` URLs.
- Record the snapshot from the base branch before the first change. A difference after a change is either a bug
  or an intended change; say which in the PR.
- In-process profiling of one page: cProfile around `app.test_client().get(path)` after a warm-up request,
  logged in as in snapshot.py; sort by cumulative time and filter to `app/`, `kettlewright/` and `system/`.

## Gotchas

- The app needs to run from the repo root (relative paths); the scripts handle that.
- To test a migration's downgrade, copy `dev.sqlite`, point `SQLALCHEMY_DATABASE_URI` at the copy,
  then `flask db downgrade <prev>` and `flask db upgrade`. Never do it on the only seeded copy.
- Production runs gunicorn with gevent (`wsgi:application`). Socket.IO behavior (rooms, broadcast to
  the roller) differs from `flask run`, so check live features in a unit test too.
