---
name: implement-spec
description: "Implement the result of /to-spec and /to-tickets in code."
disable-model-invocation: true
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/hooks/check-merge.sh" *), EnterWorktree, ExitWorktree
---

You have been provided a spec. This spec should have tickets associated with it, describing how to implement the spec.

The issue tracker should have been provided to you. If not, tell the user to run `/workflow:setup`.

The goal is the entire spec implemented on a single **integration branch**, with every ticket resolved the way the issue tracker closes work.

The tickets are not a list of steps. They are a **task graph** with blocking relationships between them. This means there is always a **frontier** of tickets which are ready to be grabbed.

Delegate all hands-on work, including debugging, to subagents, each started with a fresh context window.

Communication to and from subagents should be sparse. Communicate primarily through **context pointers**: to the spec, tickets, research notes, and previous commits. Don't duplicate information already available via pointers.

**Implementer subagents** should be run in the background where possible for maximum concurrency.

## Steps

1. Read the spec and tickets to understand the task graph.

2. (optional) Use an **exploration subagent** to conduct any exploration required by the tickets - relevant codebase files or external documentation. Ensure the exploration subagent can save files - it should save its markdown notes in a directory outside the repo, accessible by all future subagents. This lets **implementer subagents** focus on implementation rather than exploration.

3. Create the integration branch. If the issue tracker closes work through PRs, or the user asks for one, open a draft PR after the first merge in step 5 (a branch with no commits ahead of main can't open one), marked as closing the spec and tickets.

4. Use a fresh **implementer subagent** for each ticket, each in its own worktree on its own branch: start it with `isolation: "worktree"`, so that its finish checks run there. Each implementer subagent:
   - confirms its worktree is based on the integration branch before starting, and resets onto it if not;
   - then, before any other work, runs `install_command` from `.claude.local/checks.sh` in the main checkout, if it is set: once, exactly as written, from the root of its own worktree. The worktree keeps its own packages, never linked to or shared with another checkout. If the install fails, it stops there and reports the command and its output. If the finish checks then send it back, it repeats that report and changes nothing;
   - calls the Skill tool with `tdd` to build the ticket;
   - merges the integration branch tip into its own branch before reporting done

   When one reports a failed install, tell the user straight away and start no more until it is fixed, since every new worktree runs the same command.

5. When an **implementer subagent** stops for any reason but a failed install, take its ticket through the **merge gate**. Run gates one ticket at a time, so that each is checked with everything merged before it:
   - if the ticket's branch doesn't contain the integration branch tip, have a **merger subagent** merge the tip into it, in the ticket's worktree;
   - run `sh "${CLAUDE_PLUGIN_ROOT}/hooks/check-merge.sh" "${CLAUDE_PLUGIN_DATA}" <worktree path>` yourself, with a 10-minute timeout. It reruns the finish checks on the ticket's committed work, and is quick when they have already passed;
   - if it exits with 0, merge the ticket's branch into the integration branch with a **merger subagent**. Checks that could not run don't stop the merge;
   - if it exits with anything else, or the implementer says the ticket is unfinished, the ticket is **stuck**. Leave its branch unmerged and follow [Stuck tickets](#stuck-tickets).

6. If this changes the **frontier** of available tickets, kick off more **implementer subagents** to work on the new tickets. This allows for maximum concurrency.

7. Once every ticket is merged, call the Skill tool with `workflow:code-review`, by that full name, on the integration branch. Fix all issues raised by the code review in a single fresh **implementer subagent**, in its own worktree, and take that work through the merge gate too.

8. If a draft PR exists, rewrite its body (keeping the closing references), comment the code review's reports on it and mark it ready for review. Otherwise, resolve each ticket the way the issue tracker closes work, and report the integration branch. Whenever you report, finished or not, list every check that could not run, with its ticket and the reason.

9. Clean up each **implementer subagent** worktree whose branch is merged, using `git worktree remove` without `--force`. Keep every worktree with unmerged or uncommitted work, and list its path in the report.

## Stuck tickets

Every stuck ticket gets one **takeover**, even when the failure looks impossible to fix: a fresh **implementer subagent** that carries on in the same worktree. Ask the user only after it.

1. Call EnterWorktree with the ticket's worktree as `path`. A subagent starts in the folder you are in, and its finish checks run there.
2. Start the subagent in the background with no `isolation`. Point it to the ticket and the spec, and give it the output of the merge gate. It keeps the work already there, committed or not, fixes what fails, finishes the ticket, commits, and merges the integration branch tip. The packages are already installed.
3. Call ExitWorktree with `action: "keep"` straight away. The subagent stays in the ticket's worktree.
4. When it stops, run the merge gate again.

If the ticket's worktree is gone because the implementer changed nothing, this replaces steps 1 to 3: start the takeover in a new worktree as in step 4 of the main list, with the packages installed first, and give it the output of the merge gate if there is any.

If the ticket is still stuck after its takeover, tell the user straight away what still fails, the worktree's path and its branch, and ask what to do. Meanwhile, carry on with every ticket that it doesn't block. Tickets it blocks wait for the user's answer. When the user answers, start another takeover with that answer, unless they say to leave the ticket. When only stuck and blocked tickets are left, stop there, leave those tickets open, and report what was merged and what was not.
