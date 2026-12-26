import argparse
import json
import sys
from pathlib import Path
from typing import Literal

from ..decks.deck import Deck
from ..decks.deck_converter import DeckConverter
from ..decks.deck_reader import read_deck
from ..decks.deck_stats import DeckStats, DeckStatsAggregator
from ..decks.deck_validator import DeckValidator

DESCRIPTION = """Parse and write Anki plain-text deck exports without mangling them.

Deck exports contain tabs, quoted multi-line fields and HTML, so they need a
real CSV reader. This script converts a deck to JSON (safe to edit), converts
JSON back to a deck file, validates a written file by re-parsing it, and prints
quick stats.

Usage:
    uv run anki-io to-json   deck.txt  -o deck.json
    uv run anki-io to-json   deck.apkg -o deck.json
    uv run anki-io from-json deck.json -o deck_out.txt
    uv run anki-io validate  deck_out.txt
    uv run anki-io stats     deck.txt

JSON shape:
    {
      "header": {"separator": "tab", "html": "true", "tags column": "4"},
      "header_lines": ["#separator:tab", ...],
      "tags_column": 4,          # 1-based, or null
      "notes": [
        {"index": 0, "fields": ["front", "back", "extra"], "tags": ["sql::basics"]},
        ...
      ]
    }
Editing rules: keep "fields" the same length for every note (it must match the
note type), put tags in "tags" not in the fields list, and use <br> rather than
newlines inside fields unless the original deck used real newlines.

Notes that came from Anki also carry "guid", "notetype" and "deck". Keep the
guid: it is what lets an import update the note instead of duplicating it.
"""


class Arguments(argparse.Namespace):
    command: Literal["to-json", "from-json", "validate", "stats"] = "stats"
    path: str = ""
    output: str | None = None


def main() -> None:
    args = _parse_args()
    _run(args, read_deck(args.path))


def _parse_args() -> Arguments:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    _ = parser.add_argument(
        "command", choices=["to-json", "from-json", "validate", "stats"]
    )
    _ = parser.add_argument("path")
    _ = parser.add_argument("-o", "--output")
    return parser.parse_args(namespace=Arguments())


def _run(args: Arguments, deck: Deck) -> None:
    match args.command:
        case "to-json":
            _export_json(deck, args.output)
        case "from-json":
            _export_text(deck, args.output)
        case "validate":
            _validate(deck)
        case "stats":
            _print_stats(DeckStatsAggregator(deck).aggregate())


def _export_json(deck: Deck, output: str | None) -> None:
    text = DeckConverter(deck).to_json()
    if output:
        _save(deck, text, output)
    else:
        print(text)


def _export_text(deck: Deck, output: str | None) -> None:
    if not output:
        sys.exit("from-json needs -o/--output")
    _save(deck, DeckConverter(deck).to_text(), output)


def _save(deck: Deck, text: str, output: str) -> None:
    _ = Path(output).write_text(text, encoding="utf-8", newline="")
    print(f"{len(deck.notes)} notes -> {output}")


def _validate(deck: Deck) -> None:
    stats = DeckStatsAggregator(deck).aggregate()
    _print_stats(stats)
    if problems := DeckValidator(deck, stats).find_problems():
        print("\nPROBLEMS:", *problems, sep="\n  - ")
        sys.exit(1)
    print("\nOK: file re-parses cleanly.")


def _print_stats(stats: DeckStats) -> None:
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
