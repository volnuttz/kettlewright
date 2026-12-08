# Kettlewright fork (volnuttz/kettlewright)

This `.claude/` folder lives only in the fork's `main`. It must never reach
`yochaigal/kettlewright`: PR branches start from `upstream/main` (see the
kettlewright-pr skill), so they don't carry it. Never `git add .claude` on a
PR branch.

## No third-party game systems upstream

Nothing that goes into the source repo (code, comments, docs, tests, commit
messages) may name a published game system other than Cairn (e.g. Mörk Borg,
Shadowdark). Use made-up example systems (Grim, Delver) with neutral stat
names instead. PR descriptions and issue comments may mention them, and the
fork (its branches, volnuttz/kettlewright-morkborg) may hold such systems.

Why: the user doesn't want trouble with those games' authors.

Before committing on a branch meant for an upstream PR, `git grep -i` for
system names and scrub them; keep trial systems untracked
(`.git/info/exclude`) or on fork-only branches.
