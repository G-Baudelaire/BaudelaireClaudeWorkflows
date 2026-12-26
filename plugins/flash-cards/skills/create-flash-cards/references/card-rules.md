# Card rules

`lint-cards` cites these numbers.

1. **Ask one thing.** Split compound cards, repeating any shared setup. Context and examples on the back don't count as extra facts.
2. **Use cloze when the surrounding text is the cue**: lists, steps, comparisons, syntax. Each blank must be answerable on its own. One blank with no real context is a question.
3. **Make sense alone.** Name the thing instead of "this", "the figure" or "as above". Embed an image the card needs.
4. **Ask why, when or what breaks** where understanding matters. Pure definitions are fine when the exact wording or meaning is worth knowing, as in maths, vocabulary, acronyms and notation.
5. **Write a complete back.** Verify it or flag it to the user. Never invent an answer.
6. **Keep the front under two lines.** Move qualifiers to Extra, unless the question needs them.
7. **Give an example** for any rule or explanation: the smallest one that shows it, such as two to four lines of code.
8. **Connect the card.** Use hierarchical tags (`sql::joins`), 6 to 12 per hundred cards. Mention related concepts, and write contrast cards for things that get confused.

If rules conflict, prefer in order: answerable (3, 5), one thing (1, 6), worth remembering (4, 7), findable (8).

Put only the answer on the back, and everything else in Extra.

| Avoid | Use |
|---|---|
| "What is metformin's mechanism, side effect and contraindication?" | Three cards |
| "What does figure 3.2 show?" | "Which enzyme catalyses the rate-limiting step of glycolysis?" |
| A cloze that blanks a function's arguments but reads as asking what it returns | `ConceptQuestion` |
| A question with its answer blanked | `ConceptQuestion` |
| "The six comparison functors are?" | `PropertyList` |
