---
name: kettlewright-pr
description: Branch, commit and open pull requests for Kettlewright the way this project does. Work comes from the fork volnuttz/kettlewright (origin) and goes to yochaigal/kettlewright (upstream). Covers commit message style, PR descriptions with hosted before and after screenshots, issue linking, and following CI and mergeability after creation. Use in the kettlewright repo when starting work on an issue, committing, pushing, creating or updating a PR, or checking a PR's status.
---

# Kettlewright: branches, commits and PRs

Remotes: `origin` = fork `volnuttz/kettlewright` (push here); `upstream` = `yochaigal/kettlewright` (PRs go here).
The SessionStart hook adds `upstream` and fetches its main when a session starts.

**GitHub CLI, by environment** (see .claude/CLAUDE.md, "Environments"):
- **Codespace:** `env -u GITHUB_TOKEN gh ... --repo yochaigal/kettlewright`. The Codespace token only reaches the
  fork, and without `--repo` gh targets the fork.
- **Claude Code on the web:** `gh pr` and `gh issue` fail (the GitHub proxy blocks GraphQL), and the REST API may
  refuse upstream. Read public data with `curl` from api.github.com instead (no token: 60 requests an hour), and
  open PRs as described in "Open the PR" below.

## Read the issue

```bash
gh issue view <N> --repo yochaigal/kettlewright --comments                       # Codespace (env -u GITHUB_TOKEN)
curl -s https://api.github.com/repos/yochaigal/kettlewright/issues/<N> | jq -r '.title, .body'          # cloud
curl -s https://api.github.com/repos/yochaigal/kettlewright/issues/<N>/comments | jq -r '.[] | .user.login + ": " + .body'
```
Screenshots in issues (`github.com/user-attachments/...`) need a GitHub login. In a Codespace, fetch them with
`curl -L -H "Authorization: token $(env -u GITHUB_TOKEN gh auth token)"`. In the cloud they may not load:
ask the user what they show rather than guessing.

## Start work

```bash
git fetch -q upstream main && git switch -c <branch> upstream/main
```
The branch doesn't track `.claude/`. The `post-checkout` hook puts the fork's copy back as ignored files,
so the skills keep working, and the `pre-push` hook refuses a push that would carry it (or a banned game system
name) upstream. Never merge or cherry-pick the fork's `main` into a PR branch. Several commits from another
branch: cherry-pick them one by one (`git cherry-pick <sha>`; it has no `-q`), and drop any `.claude/` part
(`git cherry-pick -n`, then `git restore --staged --worktree .claude`).
Branch names are `issue-476` or `issues-482-483-488` for issue work, or a short kebab topic (`sheet-party-ui`).
Don't reuse a branch whose PR has been merged; start a new one. Bring in later upstream changes by merging
`upstream/main` into the branch (the project's history shows merges, not rebases).

## Commits

The style matches the existing log (`git log --format='%s%n%n%b' -5`):
- **Subject:** `Area: what changed, in plain words`, with issue numbers in parentheses at the end.
  For example `Whiteboard: drag tokens from the Tokens panel onto the board (#457)` or
  `Rolls: no second notification for your own roll`. No `feat:`/`fix:` prefixes. Sentence case, no period.
- **Body:** wrap at about 78 columns. Describe the problem as a user saw it, then what changed, then what
  deliberately stayed the same. Use the UI's names (Warden, party, module, article) rather than code names.
- One commit per change a reviewer would think of as one thing. A PR with "two changes, one commit each" is normal.
- Finish with the attribution line from the session's system reminder.
- Never commit `.env`, `instance/`, `dev.sqlite`, screenshots or scratch scripts.

## Before pushing

Run kettlewright-test: both suites pass, translations are compiled, migrations are checked. For UI changes,
look at the pages with kettlewright-dev on phone and desktop, and in dark mode when colors changed.

## Screenshots (any visible change)

Take before and after pairs (kettlewright-dev, "Before and after screenshots"), name them in short kebab-case
(`sheet-d.png`, `sheet-m.png`: `-d` desktop, `-m` phone), look at each one, then host them outside the PR branch:

```bash
.claude/skills/kettlewright-pr/scripts/pr_assets.sh <branch-name> $OUT/*.png
# prints "200 <url>" for each file and BASE=https://raw.githubusercontent.com/volnuttz/kettlewright/<sha>
```
It pushes a parentless commit to `refs/heads/pr-assets/<name>` on the fork, and the URLs are pinned to that sha.
Re-running it with the same name replaces the ref, but earlier URLs keep working. Every file must show `200`
before it goes in the body. A before and after composite (two shots side by side, labelled) reads better than
two separate images. Phone shots can be narrowed with `<img src="..." width="300">`, and pairs can go in a
markdown table.

## PR description

Look at the shape of recent ones first:
`gh pr list --repo yochaigal/kettlewright --author volnuttz --state merged --limit 3 --json body -q '.[].body'`
(cloud: `curl -s 'https://api.github.com/repos/yochaigal/kettlewright/pulls?state=closed&per_page=10' | jq -r '.[] | select(.user.login=="volnuttz") | .title, .body' | head -80`)

- **Title:** like a commit subject. With several changes, join them with `;`, issues at the end.
- First line: `Closes #N.` for each issue it fully fixes (`Follow-up to #478.` when that fits).
- One or two sentences on what the PR does, in user terms. With several commits: "Two changes, one commit each."
- `## <change>` sections with bullets. Each bullet starts with a **bold UI name**, then what it does now.
  For bug fixes, say what was wrong ("was squeezed beside the text and spilled over the form") and the cause
  in one clause.
- Screenshots right under the section they show.
- **What's unchanged / things to know:** ids or contracts kept, migrations (by revision id, and what
  happens to existing data), translations ("Spanish has the one new label"), anything left out on purpose.
- No "Test plan" boilerplate. Mention tests only if something notable was covered or could not be.
- Finish with the attribution line from the session's system reminder.

## Open the PR

Write the body to a file in the scratchpad (not a heredoc with backticks, which gets mangled), then push.
If the `pre-push` hook refuses, fix the branch: it found `.claude/` files or a banned game system name.

```bash
git push -q -u origin <branch>
# Codespace:
env -u GITHUB_TOKEN gh pr create --repo yochaigal/kettlewright --base main --head volnuttz:<branch> \
  --title "..." --body-file "$SCRATCH/pr_body.md"
# Claude Code on the web (REST; the proxy may refuse a repo the session isn't attached to):
gh api repos/yochaigal/kettlewright/pulls -f base=main -f head=volnuttz:<branch> -f title="..." \
  -F body=@"$SCRATCH/pr_body.md" --jq .html_url
```
If the cloud call is refused (403), don't look for another way around the proxy. Give the user the
compare link `https://github.com/yochaigal/kettlewright/compare/main...volnuttz:<branch>?expand=1`,
the title, and the body in a fenced block to paste. Update a body later with
`gh pr edit <N> --repo yochaigal/kettlewright --body-file ...` (Codespace), or hand the user the new text.

## After creating it

```bash
gh pr view <N> --repo yochaigal/kettlewright --json closingIssuesReferences -q '[.closingIssuesReferences[].number]'
gh pr checks <N> --repo yochaigal/kettlewright --watch       # Tests (python, javascript) and the Docker build
gh pr view <N> --repo yochaigal/kettlewright --json mergeable,mergeStateStatus
```
In the cloud, read the same over REST without a token:
```bash
curl -s https://api.github.com/repos/yochaigal/kettlewright/pulls/<N> | jq '{state, merged, mergeable, mergeable_state}'
curl -s "https://api.github.com/repos/yochaigal/kettlewright/commits/$(git rev-parse HEAD)/check-runs" \
  | jq -r '.check_runs[] | "\(.name) \(.status) \(.conclusion)"'
```
GitHub computes `mergeable` lazily, so `UNKNOWN` right after a push is normal. Check again after a moment.
If it reports `CONFLICTING`, merge `upstream/main` into the branch, fix the conflicts, rerun the tests and push.
Give the user the PR URL, the checks result and anything still open.

## Clean up

Once a PR is merged, delete its branch and its `pr-assets/<name>` branch on the fork (`git push origin --delete
...`) and locally. Claude Code on the web can't delete branches (the proxy refuses), so leave a list for the user
or do it from a Codespace.
