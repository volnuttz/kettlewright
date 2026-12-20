# Kettlewright fork (volnuttz/kettlewright)

Work happens here, in the fork (`origin`). PRs go to `yochaigal/kettlewright` (`upstream`). The fork's
`main` is upstream's `main` plus fork-only commits that hold this `.claude/` folder. Sessions start fresh
(Claude Code on the web clones the repo anew each time; nothing in `~/.claude` or `~/.cache` survives),
so everything a session needs to know is in this folder.

## Claude's files never go upstream

`.claude/` (this file, the skills, hooks and scripts) lives only in the fork's `main`. PR branches start
from `upstream/main` (kettlewright-pr skill), so they don't track it. The SessionStart hook
(`.claude/hooks/session-start.sh`) makes that safe without thinking about it:
- **On a PR branch `.claude/` is still there, but ignored.** After every branch switch the `post-checkout`
  git hook copies it back from `main` and lists it in `.git/info/exclude` (on `main` it takes that out
  again), so the skills and their scripts keep working and `git add -A` leaves them out. After a
  `git reset --hard` onto such a branch (no checkout, so no hook), run
  `"$(git rev-parse --git-path hooks)/post-checkout"`.
- **The `pre-push` git hook refuses** a branch that, compared with `upstream/main`, carries `.claude/`,
  `CLAUDE.md`, `AGENTS.md` or the agent docs below, or names a banned game system (below) in its changes
  or commit messages. `main` and `pr-assets/*` (screenshots) are fork-only and pass. A deliberately
  fork-only branch: `KW_FORK_ONLY=1 git push ...`. Don't use that to get a PR branch through.
- **Agent docs stay in the fork too.** Some skills in `.claude/skills/` (from Matt Pocock's set, see
  `.claude/skills/MATTPOCOCK.md`) write `GLOSSARY.md`, `CONTEXT.md`, ADRs in `docs/adr/` or setup notes in
  `docs/agents/`. Create and commit those only on the fork's `main`, never on a PR branch; `pre-push`
  refuses a PR branch that carries them.
- Never `git add -f .claude`, and never merge or cherry-pick the fork's `main` into a PR branch: take
  upstream's changes from `upstream/main`.
- Improve the skills on `main` (switch back to it, commit there, push). Changes made to `.claude/` while on
  a PR branch are untracked copies and are lost at the next switch.

## No third-party game systems upstream

Nothing that goes into the source repo (code, comments, docs, tests, commit messages) may name a published
game system other than Cairn (e.g. Mörk Borg, Shadowdark). Use made-up example systems (Grim, Delver) with
neutral stat names instead. PR descriptions and issue comments may mention them, and the fork (its
branches, volnuttz/kettlewright-morkborg) may hold such systems. The names the `pre-push` hook checks are
in `.claude/banned-names.txt`; add any new one there.

Why: the user doesn't want trouble with those games' authors.

Keep trial systems untracked (`.git/info/exclude`) or on fork-only branches.

## Environments

**Claude Code on the web** (`CLAUDE_CODE_REMOTE=true`):
- **Setup:** the SessionStart hook adds `upstream`, fetches its main, installs the git hooks and starts
  building the dev venv in the background. `kettlewright-dev/scripts/venv.sh` waits for that build.
- **Toolchains:** Python and uv are preinstalled, and uv downloads the version in `.python-version`.
  Node 22 is the default; CI uses Node 24, which is at `/opt/node24/bin`
  (`export PATH=/opt/node24/bin:$PATH`). Run `npm ci` before ESLint and Prettier.
- **Browser:** Chrome is at `$CHROME_PATH`, and `shoot.py` uses it. Playwright's own browser downloads
  are blocked there.
- **GitHub:** git push goes through a proxy. `gh pr ...` and `gh issue ...` fail (the proxy blocks
  GraphQL). The REST API (`gh api repos/...`) works for the repos attached to the session, and may refuse
  `yochaigal/kettlewright`. kettlewright-pr has the fallbacks: reading issues with `curl` from
  api.github.com, and opening the PR from a compare link.
- **Branch deletion** is refused by the proxy, so clean up branches from a Codespace or locally.
- **Background processes** (the dev site) end when the session's VM pauses. Restart them with
  `devsite.sh start`.

**GitHub Codespace:**
- **Debug mode:** the Codespace sets `FLASK_DEBUG=1`, `FLASK_ENV=development` and
  `FLASK_APP=app:application`. Unset the first two for anything that should behave like production
  (timings, compression, caching).
- **Upstream access:** its `GITHUB_TOKEN` only reaches the fork. For anything on `yochaigal/kettlewright`
  (PRs, issues, edits), run `env -u GITHUB_TOKEN gh ...`, which uses the user's own `gh auth login`. If
  that login is missing, ask the user to run `gh auth login`.
- **Node** isn't on PATH. Playwright's bundled one works for `node --test`:
  `$(ls -d $V/lib/python*/site-packages/playwright/driver/node)`.

## Related repos

`volnuttz/kettlewright-rs` (private) is a Rust port of the backend: upstream's history plus `rust/`, with
its own `.claude/`. Keep its work out of this fork's branches and upstream PRs.
