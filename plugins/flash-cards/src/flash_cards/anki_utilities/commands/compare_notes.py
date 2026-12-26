import argparse
import json

from ..decks.deck_reader import read_deck
from ..decks.note_comparer import compare_notes

DESCRIPTION = """Compare new notes with an existing deck before adding them.

Prints JSON that sorts the new notes into:
    new         no side matches a note in the deck or an earlier new note
    duplicates  every side that must be unique matches: leave the note out
    clashes     one side matches: a homonym, a synonym or a mistake. Both cards
                need a hint in [square brackets] on the side that matches

Cards asked in both directions need a unique front and a unique back. One-way
cards need a unique front, and cloze notes a unique text. HTML, spacing, case
and end punctuation are ignored. Korean vocab is only compared with Korean
vocab, and "skipped" counts the notes left out because of that.

Usage:
    uv run compare-notes new.json --deck export.apkg
"""


class Arguments(argparse.Namespace):
    path: str = ""
    deck: str = ""


def main() -> None:
    args = _parse_args()
    report = compare_notes(read_deck(args.path).notes, read_deck(args.deck).notes)
    print(json.dumps(report, indent=2, ensure_ascii=False))


def _parse_args() -> Arguments:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    _ = parser.add_argument("path", help="deck JSON with the new notes")
    deck_help = "existing deck: .apkg, .txt, .tsv, .csv or .json"
    _ = parser.add_argument("--deck", required=True, help=deck_help)
    return parser.parse_args(namespace=Arguments())


if __name__ == "__main__":
    main()
