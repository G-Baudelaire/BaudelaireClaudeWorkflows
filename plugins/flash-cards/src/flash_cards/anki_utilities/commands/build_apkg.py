import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from ..decks.deck_json import DeckJson, NoteJson
from ..packaging.package_builder import build
from ..packaging.package_updater import update
from ..packaging.package_verifier import verify

DESCRIPTION = """Build an Anki .apkg from deck JSON, using this skill's canonical note types.

Why this exists: a plain TSV import makes the user pick a note type by hand, and
cloze cards silently break if they land on a Basic type. An .apkg carries the note
type, its templates and its CSS with it, so the deck renders correctly on import.

The note types live in notetypes/notetypes.json and MUST be reused
verbatim. Their ids are load-bearing, as the comment in that file explains.

Usage:
    uv run build-apkg deck.json -o out.apkg
    uv run build-apkg deck.json -o out.apkg --deck "Technical Aspects::SQL"
    uv run build-apkg deck.json -o out.apkg --verify
    uv run build-apkg deck.json -o update.apkg --base export.apkg --verify

With --base, notes are matched to the export by guid and only new and changed
notes are packaged, so review history survives the import. A note with no guid is
new. A note whose "notetype" changed goes onto a temporary type that keeps its
history; the report's "next_steps" say how to finish. The build stops if a guid is
unknown, or if a note without one duplicates a note in the export.

Input JSON — either the shape anki-io emits, or:
    {"deck": "Technical Aspects::SQL",
     "notes": [{"fields": ["front", "back", "extra"], "tags": ["sql::joins"]},
               {"fields": ["Text with {{c1::blank}}", "back extra"],
                "tags": ["sql::ddl"], "cloze": true}]}

A note is treated as cloze when it sets "cloze": true, or when field 0 contains
"{{c<n>::". Basic notes take 2 or 3 fields (Extra may be omitted). A note can
name its note type instead, as "notetype": "basic_reversed" (a NoteType, which
is a key of notetypes.json). The classes in formats/ set it for you. A note can
also carry its own "deck" and "guid", as `anki-io to-json export.apkg` writes them.
"""


BASE_HELP = "the user's own .apkg export: package only what changed since"
DECK_HELP = "deck for notes without their own (overrides the JSON's)"
VERIFY_HELP = "re-import the result and print what landed"


class Arguments(argparse.Namespace):
    input: str = ""
    output: str = ""
    base: str | None = None
    deck: str | None = None
    verify: bool = False


def main() -> None:
    args = _parse_args()
    try:
        _print_json(_package(args))
    except (ValueError, FileNotFoundError) as error:
        sys.exit(str(error))
    if args.verify and Path(args.output).exists():
        _print_json(verify(args.output))


def _package(args: Arguments) -> Mapping[str, object]:
    content = Path(args.input).read_text(encoding="utf-8")
    deck = cast(DeckJson | list[NoteJson], json.loads(content))
    if args.base:
        return update(deck, args.base, args.output, args.deck)
    return build(deck, args.output, args.deck)


def _parse_args() -> Arguments:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    _ = parser.add_argument("input", help="deck JSON")
    _ = parser.add_argument("-o", "--output", required=True, help="output .apkg")
    _ = parser.add_argument("--base", help=BASE_HELP)
    _ = parser.add_argument("--deck", help=DECK_HELP)
    _ = parser.add_argument("--verify", action="store_true", help=VERIFY_HELP)
    return parser.parse_args(namespace=Arguments())


def _print_json(report: Mapping[str, object]) -> None:
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
