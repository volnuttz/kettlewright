---
name: kettlewright-test
description: Run and write tests for the Kettlewright repo (Flask + Jinja + HTMX + Socket.IO, native ES modules) the way CI does. Covers pytest with xdist, node --test for JS modules, its fixtures and multi-user test pattern, translation (.po/.mo) and Alembic migration checks. Use in the kettlewright repo when running tests, adding tests for a change, checking a change before commit or PR, or when CI fails.
---

# Kettlewright: tests

CI (`.github/workflows/tests.yml`) runs three jobs on every PR to `main`: `uv run --frozen pytest -n auto`
on the Python in `.python-version` (deps from `uv.lock`), `node --test 'tests/js/**/*.test.mjs'` on Node 24, and
lint (below).
All must pass. Locally the tests take about 17s and 15s.

```bash
V=$(.claude/skills/kettlewright-dev/scripts/venv.sh)        # shared venv, built once
$V/bin/python -m pytest -q -n auto -p no:warnings              # all Python tests
$V/bin/python -m pytest -q tests/unit/test_campaigns.py::test_name
node --test 'tests/js/**/*.test.mjs'                           # all JS (prints ℹ pass / ℹ fail)
node --test tests/js/own_rolls.test.mjs
```

The shared venv uses the Python in `.python-version`, like CI and the Docker image (uv downloads it if needed).

**Node, by environment:**
- **Claude Code on the web:** Node 22 is the default and Node 24 (CI's) is at `/opt/node24/bin`, so run
  `export PATH=/opt/node24/bin:$PATH` first.
- **Codespace:** no node on PATH. Use Playwright's bundled one:
  `N=$(ls -d $V/lib/python*/site-packages/playwright/driver/node); $N --test 'tests/js/**/*.test.mjs'`.
  For ESLint and Prettier there, `npm ci` needs npm: install Node, or leave lint to CI and say so.

Lint, as the CI lint job runs it (`npm ci` once for ESLint and Prettier):

```bash
$V/bin/ruff check . && $V/bin/ruff format --check .     # `$V/bin/ruff format .` fixes formatting
$V/bin/mypy                                              # kettlewright/ and app/models/types.py so far
npm run lint && npm run format:check                     # ESLint; Prettier (JS only; `npm run format` fixes)
```
To see whether a failure is new: `git stash`, rerun that one test, `git stash pop`.

## What to test

- **Every behavior change gets a test** in the area's existing file under `tests/unit/` (or `tests/js/`).
  Add a new file only for a new area. Name tests as sentences: `test_only_the_warden_can_rename`.
- **Permissions:** for any route that reads or changes campaign, party or character data, assert the owner
  succeeds and that another user gets 403/404. A player sees revealed content only, and a Warden-only
  action is refused for players. Authorization gaps have been real bugs here (#212, #443).
- **Templates:** test the rendered HTML with `get_data(as_text=True)`. Cut it to the section you care about
  (`html[html.index('id="wiki-sidebar"'):]`) and assert ids, hrefs and order. Don't assert whole pages.
- **JS:** modules in `app/static/src/js/` are plain ES modules. Keep logic in DOM-free exported functions so
  `node --test` can import them directly (see `tests/js/own_rolls.test.mjs`). Use `node:test` and
  `node:assert/strict`, with no npm packages.

## Fixtures (tests/conftest.py, tests/helpers.py)

- `app`: one app per xdist worker with an empty DB. Rows are deleted and `app.config` and Babel are restored
  after each test. `app_with_babel` adds English translations (use it when templates render). `client`,
  `app_context`, and `fresh_app` (only to add hooks or blueprints).
- `login(client, user_id)` and `clients_for(app, [1, 2])` give logged-in clients without going through a form.
- **Make requests outside `with app.app_context():`.** Inside one, Flask-Login's cached user leaks
  between clients. That's also why pytest-flask is disabled (`-p no:flask`).
- Build rows with the same helpers the app uses (`create_campaign`, `create_party`, `add_module` in `app/lib/`),
  then `db.session.commit()` and leave the context before making requests.

## Translations

Languages: `de es pl pt_BR ru uk` in `app/translations/*/LC_MESSAGES/`. **Both `.po` and the compiled `.mo`
are committed.** Spanish is complete and has to stay complete; the others are partial.

- A new user-visible string (`_()` in Python, `{{ _('...') }}` in Jinja) gets a Spanish entry. Add the
  others when you can translate them well. Append to the end of `messages.po` with a `#.` comment
  saying where it appears.
- A renamed msgid has to be renamed in every `.po` that has it, or the translation is lost silently.
- Then compile and confirm nothing else changed:
  `$V/bin/pybabel compile -d app/translations 2>&1 | grep -i error; git status --short app/translations`.
- Don't run `pybabel extract` or `update` for a small change. It rewrites huge files and makes the diff noisy.

## Migrations (Alembic via Flask-Migrate)

- Files are `migrations/versions/NNNa01_short_name.py` with `revision = 'NNNa01'`, chained by
  `down_revision` to the current head (`ls migrations/versions | sort | tail -3`). The module docstring
  explains the columns and why.
- Use `op.batch_alter_table` (SQLite). Give new non-null columns a `server_default`. Write a real `downgrade()`.
- Data migrations must be safe on real databases: skip rows that something visible still depends on,
  and keep their behavior stable for existing users (see `512a01_module_description.py`).
- Check upgrade and downgrade on a copy of the dev DB (kettlewright-dev). Add a unit test for any data transformation.

## Before calling it done

1. Run both suites. Every test passes; report the counts, and if some fail, say so with the output.
2. Run `git diff --stat` and check there are no stray `.mo` changes, scratch files, `instance/` or `.env`.
3. For UI changes, also run the page smoke test in kettlewright-dev (phone and desktop).
