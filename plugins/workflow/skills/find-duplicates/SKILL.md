---
name: find-duplicates
description: "Compare every Python function in the repo with every other, and report the likely duplicates."
disable-model-invocation: true
allowed-tools: Bash(sh "${CLAUDE_PLUGIN_ROOT}/hooks/find-similar.sh" *)
---

Find functions across the whole repo that should be merged. Only report: change no code.

## 1. List the similar functions

Run `sh "${CLAUDE_PLUGIN_ROOT}/hooks/find-similar.sh" "${CLAUDE_PLUGIN_DATA}"` with a 10-minute timeout. The first run in a repo is the slowest, and a run that times out carries on where it stopped when you run it again.

It prints one pair per line, highest score first: `0.98 a.py:12 load_deck ~ b.py:40 read_deck`. If it prints nothing, the workflow is off or not set up here: tell the user to run `/workflow:setup`. If it could not run, show the user why. Stop in either case, or if there are no pairs.

## 2. Judge them with sub-agents

Split the pairs into groups of up to 25, keeping pairs that share a function together. Start one sub-agent per group, all in parallel, each with a fresh context window. Give each one its pairs and this brief:

> A high score only means that two functions look alike. For each pair, read both functions and their callers, then decide whether it is a **duplicate**: one should replace the other, or both should share code. It is not a duplicate if they only share a shape, or would change for different reasons. For each duplicate, report both locations, what they share, and the smallest fix. Then list the other pairs with a reason of a few words each. Don't edit anything.

## 3. Report

Combine the reports into one list of duplicates, with the most worthwhile fix first. Merge pairs that describe the same duplicate. End with how many pairs were judged and how many were duplicates, and ask the user which ones to fix.
