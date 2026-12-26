---
name: create-flash-cards
description: Turn source material (notes, docs, transcripts, code, textbook excerpts, an existing deck) into Anki flashcards, or audit and rewrite cards that already exist. Use this whenever the user mentions flashcards, Anki, spaced repetition, cloze deletions, .apkg/.txt/.tsv/.csv deck exports, "cards for X", "help me memorise X", "review my deck", or asks to improve, split, tag, or clean up cards they wrote by hand — even if they don't say the word "Anki". Also use for Korean and English word pairs to learn or add to a deck, and when the user drops a set of notes and asks how to study or revise them.
---

Read `references/card-rules.md` before writing or editing a card, and `references/korean-vocab.md` for Korean.

Run every command as `uv run --project "${CLAUDE_PLUGIN_ROOT}" <command>`. `--help` explains its input and output.

## 1. Read the deck

For a deck the user already studies, ask for a fresh `.apkg` export. An old one overwrites edits made since. Convert it with `anki-io to-json export.apkg -o deck.json`, and never change or drop a `guid`. Text exports convert the same way.

Match the deck's style and tags.

## 2. Write new cards

1. List the atomic facts in the source first. Don't pad, and don't merge facts.
2. Pick a format for each fact from `${CLAUDE_PLUGIN_ROOT}/src/flash_cards/anki_utilities/formats/__init__.py`, and copy its example from `examples.py` beside it.
3. Write a Python script ending in `Deck("<deck name>", notes).write("new.json")`, and run it with `python <script>.py`.
4. For an existing deck, run `compare-notes new.json --deck export.apkg`. Leave out duplicates. For a clash, propose a short `[hint]` on the matching side of both cards, and apply it once the user agrees. Then add the new notes to `deck.json`, each with its `deck`.

If you can't write a clear back, ask the user.

## 3. Check and improve

Run `lint-cards <deck>.json --report lint.md`, for new cards too. Always fix flags with rule `-`. Read the card before acting on the others.

Then read every card for what the linter can't see: backs that answer another question, untestable questions, wrong or outdated facts, and missing neighbours.

- When splitting a card, keep the `guid` on the part closest to the original.
- To change a note's type, set `notetype`.
- Ask before deleting a card.

## 4. Build

- New deck: `build-apkg new.json -o <name>.apkg --verify`
- Update: `build-apkg deck.json -o update.apkg --base export.apkg --verify`, then `dry-run-apkg <collection.anki2> update.apkg`. Add `--merge-notetypes` if the build report says so. Explain any problem it lists, or say if you couldn't find the collection.
- Text file, only if the user asks: `anki-io from-json deck.json -o <name>.txt`, then `anki-io validate <name>.txt`

## 5. Report

Keep it short:

- counts, and problems by rule with an example or two
- decisions for the user: unverified facts, suggested deletions, remaining clashes, gaps
- source material you skipped, and why
- for an update, every `next_steps` entry, in order
