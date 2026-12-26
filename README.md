# BaudelaireClaudeWorkflows

My Claude Code plugins and workflow files, kept in one place so I can reinstall them on any machine.

## Contents

| Path | What it is |
| --- | --- |
| `plugins/programming-coach` | `/programming-coach:coach` turns on coaching mode (questions and hints, no written solutions) for LeetCode-style practice or any learning project. |
| `plugins/flash-cards` | The `create-flash-cards` skill: builds and audits Anki decks as `.apkg` files, with Korean text-to-speech audio. Needs `uv` and `ffmpeg`. |
| `plugins/coding-standards` | `/coding-standards:setup` makes Claude's code pass my own standards and the team's checks in Rust, Python, TypeScript and JSON. Also `/coding-standards:grilling`, an interview for sharpening plans. Needs `jq`, `curl`, `npm` and `uv`. |
| `.claude-plugin/marketplace.json` | Makes this repo installable as a plugin marketplace. |

## Install the plugins

```
/plugin marketplace add G-Baudelaire/BaudelaireClaudeWorkflows
/plugin install programming-coach@baudelaire-workflows
/plugin install flash-cards@baudelaire-workflows
/plugin install coding-standards@baudelaire-workflows
```

## Coaching mode

Type `/programming-coach:coach` at the start of a practice or learning session. It stays on until you say "stop coaching".

## Coding standards

In a repo you have just cloned, install its dependencies, check out the main branch and run `/coding-standards:setup`. Nothing runs in a repo until you do. Run it again when the team changes its pipelines.

| When | What must pass |
| --- | --- |
| Claude finishes | My linters on every changed file (functions up to 10 lines, no deep nesting, no comments, one JSON key per line), no new type problems in Python (including `Any`), no new secrets or vulnerable dependencies, and the team's quick checks |
| Claude pushes | All of the above, no secrets in unpushed commits, and the team's full pipeline |

- Problems already on the main branch are ignored by my linters.
- Python types are checked with basedpyright, which needs the project's packages in `.venv`. It is left to the team if their quick checks already run it.
- Claude pauses after 3 attempts without progress.
- New suppressions and changed linter settings are listed when Claude finishes, but don't block it.
- Setup allows file edits and the team's simple checks. My own Claude Code permission mode decides the rest.
- Everything is private: settings live in `.git/coding-standards.sh` and `.claude/settings.local.json`, and `.git/coding-standards.html` explains them.
- `CODING_STANDARDS=off claude` starts a session without the checks.

The rules are in `plugins/coding-standards/standards`. To run the tests: `uv run --with pytest-xdist pytest -n auto plugins/coding-standards/tests`. They keep their tools in `~/.cache/coding-standards-tests`.

## How this repo is set up

This repo lives in `~/.claude` itself. `.gitignore` ignores everything by default and re-includes only my own plugins and skills, so credentials, history and sessions can never be committed by accident. To track something new, add a `!` exception to `.gitignore` first.
