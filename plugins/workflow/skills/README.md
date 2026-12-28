# Where these skills come from

Every skill here except `setup` and `find-duplicates` was copied from [mattpocock/skills](https://github.com/mattpocock/skills) by Matt Pocock, version 1.3.2, commit `688f28b1fffc493a91d0d92f4a41ec1a8a853194`. They are used under the MIT licence in [LICENSE](LICENSE), and some have been changed since.

Those two are my own. `setup` includes Matt's issue tracker and triage label templates, and replaces his `setup-matt-pocock-skills`.

## What I changed

| Skill | Change |
| --- | --- |
| `code-review` | Runs the finish checks and looks for similar functions first, and starts from the branch point by default |
| `implement`, `implement-spec` | Call `workflow:code-review` by its full name, because Claude Code has its own `code-review` |
| `implement-spec` | Installs the project's packages in each new worktree, merges only work that passed the finish checks, and gives a stuck ticket one more try |
| `domain-modeling` | Writes only to the private docs folder |
| `ask-matt` | Mentions `find-duplicates` |
| Any that mentioned `setup-matt-pocock-skills` | Point to `/workflow:setup` |

Matt's Codex metadata (`agents/openai.yaml`) was left out.

## Bringing in Matt's updates

1. Clone his repo and run `git diff 688f28b1fffc493a91d0d92f4a41ec1a8a853194 HEAD -- skills/engineering skills/productivity`.
2. Apply the changes you want here. His folders are `skills/engineering/<name>` and `skills/productivity/<name>`; here they are all `skills/<name>`.
3. Update the version and commit above.
