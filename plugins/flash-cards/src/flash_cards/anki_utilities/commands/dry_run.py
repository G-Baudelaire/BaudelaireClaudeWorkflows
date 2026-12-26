import argparse
import json
import sys

from ..rehearsal.import_rehearsal import rehearse_import

DESCRIPTION = """Rehearse importing an .apkg into a copy of a real Anki collection.

The collection is opened read-only and copied to a temporary folder, so the original
is never changed. The package is imported into the copy, and the notes, cards,
scheduling, review log, tags and media are compared before and after. Prints a JSON
report and exits with status 1 if it lists any problems.

Usage:
    uv run dry-run-apkg collection.anki2 deck.apkg
    uv run dry-run-apkg collection.anki2 deck.apkg --merge-notetypes

On macOS the collection is in ~/Library/Application Support/Anki2/<profile>/.
"""


class Arguments(argparse.Namespace):
    collection: str = ""
    package: str = ""
    merge_notetypes: bool = False


def main() -> None:
    args = _parse_args()
    report = rehearse_import(args.collection, args.package, args.merge_notetypes)
    print(json.dumps(report, indent=2))
    if report["problems"]:
        sys.exit(1)


def _parse_args() -> Arguments:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    _ = parser.add_argument("collection", help="collection.anki2 to copy")
    _ = parser.add_argument("package", help=".apkg to import into the copy")
    merge_help = "import with Anki's 'Merge note types' option ticked"
    _ = parser.add_argument("--merge-notetypes", action="store_true", help=merge_help)
    return parser.parse_args(namespace=Arguments())


if __name__ == "__main__":
    main()
