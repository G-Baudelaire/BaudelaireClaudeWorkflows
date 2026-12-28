# BaudelaireClaudeWorkflows

My Claude Code plugins and workflow files, kept in one place so I can reinstall them on any machine.

## Contents

| Path | What it is |
| --- | --- |
| `plugins/programming-coach` | `/programming-coach:coach` turns on coaching mode (questions and hints, no written solutions) for LeetCode-style practice or any learning project. |
| `plugins/flash-cards` | The `create-flash-cards` skill: builds and audits Anki decks as `.apkg` files, with Korean text-to-speech audio. Needs `uv` and `ffmpeg`. |
| `plugins/workflow` | Takes work from idea to shipped with [Matt Pocock's skills](https://github.com/mattpocock/skills), and makes Claude's code pass my own standards and the team's checks in Rust, Python, TypeScript and JSON. Needs `jq`, `curl`, `npm` and `uv`. |
| `.claude-plugin/marketplace.json` | Makes this repo installable as a plugin marketplace. |

## Install the plugins

```
/plugin marketplace add G-Baudelaire/BaudelaireClaudeWorkflows
/plugin install programming-coach@baudelaire-workflows
/plugin install flash-cards@baudelaire-workflows
/plugin install workflow@baudelaire-workflows
```

`workflow` replaces `coding-standards` and Matt Pocock's own plugin, so uninstall both if you have them.

## Coaching mode

Type `/programming-coach:coach` at the start of a practice or learning session. It stays on until you say "stop coaching".

## Workflow

In a repo you have just cloned, install its dependencies, check out the main branch and run `/workflow:setup`. No checks run in a repo until you do. Run it again when the team changes its pipelines, or when Claude says that your config uses old names.

1. `/workflow:grill-with-docs` sharpens the idea.
2. `/workflow:to-spec` and `/workflow:to-tickets` write it down, if it needs more than one session.
3. `/workflow:implement` builds one ticket, or `/workflow:implement-spec` builds them all. Both end with `/workflow:code-review`, which runs the finish checks first so everything is fixed in one go.
4. `/workflow:pr` writes the pull request, and `/workflow:retro` suggests what to improve.

`/workflow:find-duplicates` compares every Python function in the repo and reports the ones worth merging. `/workflow:ask-matt` helps you choose. Where the skills came from, and how to bring in Matt's updates, is in `plugins/workflow/skills/README.md`.

### Similar functions

`/workflow:code-review` compares each new or changed Python function with the whole repo, and the review decides which are really duplicates. Nothing blocks on it.

- A model that runs on this machine ([Jina v2 code](https://huggingface.co/jinaai/jina-embeddings-v2-base-code)) turns each function into a vector, so no code is sent anywhere to compare it.
- Each function lists up to 3 others scoring at least 0.75. Both numbers are at the top of `plugins/workflow/hooks/find_similar.py`.
- Only the first 1,024 tokens of a function are compared, which is far more than most have.
- The model relies heavily on names, so a copy with everything renamed can be missed.
- `test_...` functions are skipped, but test helpers are not.
- Vectors are kept in `.claude.local/functions.db`. Delete it whenever you like, and the next run rebuilds it.
- `/workflow:setup` installs the model and its packages, so the plugin's tools take about 1 GB. It doesn't work on Intel Macs, where reviews say so and carry on.

### Checks

| When | What must pass |
| --- | --- |
| Claude finishes | My linters on every changed file (functions up to 10 lines, no deep nesting, no comments, one JSON key per line), type hints on every new Python and TypeScript function, no new type problems in either (including `Any`), no new secrets or vulnerable dependencies, and the team's quick checks (`quick_checks`) |
| A subagent that changed code finishes | The same, in the subagent's own folder and including work it has committed |
| `/workflow:implement-spec` merges a ticket | The finish checks again, in the ticket's worktree, with everything committed |
| Claude pushes | My checks above, no secrets in unpushed commits, then the team pipeline (`team_pipeline`). The quick checks run only when there is no team pipeline |

- Problems already on the main branch are ignored by my checks, so old untyped functions can be edited without typing them.
- `quick_checks` and `team_pipeline` are set in `.claude.local/checks.sh`, and each holds one or more commands, one per line. They used to be called `checks` and `push_checks`. A config with an old name gives a notice when Claude finishes changing code, and blocks its pushes until you run `/workflow:setup`, which moves the commands over.
- `install_command` is optional, and is set there too. `/workflow:implement-spec` runs it once in each new worktree before work starts, so each has its own packages. Setup times it and says if it is slow. The model for similar functions and its saved vectors are shared by every worktree.
- My checks run first, then the team's, even when the team already checks types. Claude gets one list, with mine first.
- Python types are checked with basedpyright, which needs the project's packages in `.venv`.
- TypeScript is checked by its compiler in strict mode, using the nearest `tsconfig.json`. It needs the project's packages in `node_modules`, and skips files that the config leaves out.
- A check that can't run, such as a missing tool or a Python repo without a `.venv`, is only a notice when Claude or a subagent finishes, but it blocks a push. Both say which check and why. Setup warns about missing packages. TypeScript files that the config leaves out don't block a push.
- A mistake in `checks.sh`, or a `base` branch that can't be found, gives a notice at finish, blocks a push, and is reported by the merge check and the review instead of "nothing failed".
- A branch that only deletes files gets the team's commands, apart from those that use `$changed`, since there are no files to give them.
- Missing type hints are reported even when types can't be checked.
- Code that passed when Claude finished isn't checked again on a push, apart from secrets in commits and the team pipeline.
- Pushes by subagents and from worktrees are checked in the same way. Your own pushes from a terminal are not checked.
- Claude can push only the commit checked out in the folder it works in, with everything committed in an earlier command, since the checks read the files there. Any other command that moves the branch, such as a merge, pull, rebase or reset, must also run in an earlier command. It is told to push another worktree or branch from its own folder. `git push --all`, `--mirror` and tags on unchecked commits are refused too. Deleting a remote branch sends no code, so it isn't checked. This guards against mistakes, not evasion: a push hidden in `bash -c`, `eval` or `xargs`, or widened by git settings such as `push.default=matching`, is not seen.
- Claude pauses after 3 attempts without progress, or 10 in total. Each session is counted separately. A subagent stops at the same limits, and its work stays where it is.
- `/workflow:implement-spec` doesn't merge work that fails. One fresh subagent takes over the ticket in the same worktree, and if that gets stuck too, Claude asks you. Tickets that it doesn't block carry on, and unmerged worktrees are kept. Checks that couldn't run don't stop a merge, but are listed in the final report.
- Subagents that changed nothing, such as reviewers, finish without checks. The code is compared with how it was when the subagent started, so edits made by others in the same folder count too.
- New suppressions and changed linter settings are listed when Claude finishes, but don't block it.
- Setup allows file edits, the team's simple checks, a simple install command and the check before a merge, which only reports. The last rule names this version of the plugin, so run setup again after an update. My own Claude Code permission mode decides the rest.
- Everything is private. Checks, glossary, decision records and issue tracker settings live in `.claude.local`, which git ignores, and `.claude.local/workflow.html` explains them. That page has a clickable flowchart of how and when the checks run, with the repo's own commands. Nothing backs that folder up, so copy it before re-cloning.
- Claude asks before changing `.claude.local/checks.sh`, because the hooks run its commands.
- `CODING_STANDARDS=off claude` starts a session without the checks and rules.

The rules are in `plugins/workflow/standards`. To run the tests: `uv run --with pytest-xdist pytest -n auto plugins/workflow/tests`. They keep their tools in `~/.cache/coding-standards-tests`.

## How this repo is set up

This repo lives in `~/.claude` itself. `.gitignore` ignores everything by default and re-includes only my own plugins and skills, so credentials, history and sessions can never be committed by accident. To track something new, add a `!` exception to `.gitignore` first.
