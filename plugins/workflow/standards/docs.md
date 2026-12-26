The user's private project docs live in `FOLDER`, which git ignores. The team never sees them.

- When a skill names `GLOSSARY.md`, `GLOSSARY-MAP.md`, `CODING_STANDARDS.md`, `docs/adr/`, `docs/agents/`, `.scratch/` or `.out-of-scope/`, use that path inside `FOLDER`, even from another worktree. Save research notes in `docs/research/` there. Create files only when there is something to write.
- If the team keeps its own version in the repo, read both, but write only to the private one.
- Never mention these files in commits, pull requests or issues. Teammates can't open them.
- Before exploring the code, read the glossary and any decision records for that area. Name things as the glossary does, and say so when your work contradicts a decision record.
- The issue tracker is described in `docs/agents/issue-tracker.md`, and the triage labels in `docs/agents/triage-labels.md`.
- To enforce a new rule automatically, suggest adding a command to `checks.sh` in `FOLDER`, not to the team's linters or pipelines.

Files there now:
