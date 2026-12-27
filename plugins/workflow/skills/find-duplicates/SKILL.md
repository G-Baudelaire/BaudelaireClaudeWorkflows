---
name: find-duplicates
description: "Compare every Python function in the repo with every other, and report the likely duplicates."
disable-model-invocation: true
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/hooks/find-similar.sh" *)
---

Find functions across the whole repo that should be merged. Only report: change no code.

## 1. List the similar functions

Run `sh "${CLAUDE_PLUGIN_ROOT}/hooks/find-similar.sh" "${CLAUDE_PLUGIN_DATA}"` with a 10-minute timeout. The first run in a repo is the slowest, and a run that times out carries on where it stopped when you run it again.

It prints one pair per line, highest score first: `0.98 a.py:12 load_deck ~ b.py:40 read_deck`. Stop and tell the user if:

- there are no pairs
- it could not run: show why
- it prints nothing: if `echo "$CODING_STANDARDS"` prints `off`, they need a session without that setting. Otherwise this repo needs `/workflow:setup`.

If there are more than 250 pairs, tell the user how many and ask how many to judge, highest scores first.

## 2. Judge them with sub-agents

Split the pairs into groups of up to 25, keeping pairs that share a function together. Start one sub-agent per group, all in parallel, each with a fresh context window. Give each one its pairs and the brief in `${CLAUDE_PLUGIN_ROOT}/standards/similar-functions.md`, pasted in full.

## 3. Report

Combine the reports into one list of duplicates, with the most worthwhile fix first. Merge pairs that describe the same duplicate. End with how many pairs were judged and how many were duplicates, and ask the user which ones to fix.
