# Matt Pocock's skills (vendored)

These skills are copied verbatim from https://github.com/mattpocock/skills (MIT, see
MATTPOCOCK-LICENSE), commit 6634aff3416b6cd9cc6ac825ab68349096ff35eb (plugin version 1.3.2): the 27 skills its Claude Code plugin ships
(skills/engineering and skills/productivity), flattened into .claude/skills/<name>.

Name overlaps to know about: `code-review` shadows Claude Code's built-in /code-review, and `pr` covers
ground that kettlewright-pr owns here. For Kettlewright PRs, kettlewright-pr's rules (upstream target, no
.claude/, banned names) win.

Files these skills write outside .claude/ (GLOSSARY.md, CONTEXT.md, docs/adr/, docs/agents/, AGENTS.md,
CLAUDE.md) are fork-only like the rest of Claude's files: write and commit them on the fork's main only, never
on a PR branch for upstream. The pre-push hook refuses a PR branch that carries them.

To update: clone the repo, then for each path in .claude-plugin/plugin.json's "skills" copy the folder over
.claude/skills/<basename>, and bump the commit above.
