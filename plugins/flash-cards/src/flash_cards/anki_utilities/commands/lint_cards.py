import argparse
import json
from pathlib import Path

from ..decks.deck_reader import read_deck
from ..linting.deck_linter import lint_deck
from ..linting.lint_report import render_report
from ..linting.lint_summary import build_summary

DESCRIPTION = """Flag mechanical violations of the 8 flashcard rules in a deck.

Input is the JSON produced by `anki-io to-json` (or the deck file itself,
which is converted internally). Output is a markdown report plus a JSON summary.

The checks look at *shape*, not meaning: they cannot tell whether a back
actually answers its front, whether a fact is correct, or whether a card is
worth having. Treat every flag as a prompt to read the card, not a verdict.

Usage:
    uv run lint-cards deck.json --report lint.md
    uv run lint-cards deck.txt  --report lint.md --json lint.json
"""


class Arguments(argparse.Namespace):
    path: str = ""
    report: str | None = None
    json_out: str | None = None
    max_examples: int = 6


def main() -> None:
    args = _parse_args()
    result = lint_deck(read_deck(args.path).notes)
    report = render_report(result, args.max_examples)
    if args.report:
        _save("report", report, args.report)
    else:
        print(report)
    if args.json_out:
        summary = json.dumps(build_summary(result), indent=2, ensure_ascii=False)
        _save("json  ", summary, args.json_out)


def _parse_args() -> Arguments:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    path_help = "deck JSON (from anki-io to-json) or a deck .txt/.tsv/.csv"
    examples_help = "cards shown per issue in the report"
    _ = parser.add_argument("path", help=path_help)
    _ = parser.add_argument("--report", help="write markdown report here")
    _ = parser.add_argument("--json", dest="json_out", help="write JSON summary here")
    _ = parser.add_argument("--max-examples", type=int, help=examples_help)
    return parser.parse_args(namespace=Arguments())


def _save(label: str, text: str, path: str) -> None:
    _ = Path(path).write_text(text, encoding="utf-8")
    print(f"{label} -> {path}")


if __name__ == "__main__":
    main()
