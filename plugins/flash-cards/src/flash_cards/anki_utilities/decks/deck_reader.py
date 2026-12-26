import csv
import io
from itertools import takewhile
from pathlib import Path

from ..anki_collection.note_reader import read_notes
from ..anki_collection.package_importer import import_package
from ..anki_collection.scratch_collection import open_scratch_collection
from .deck import Deck, get_delimiter, parse_columns
from .deck_json import NoteJson, load_deck_json
from .note import Note


def read_deck(path: str) -> Deck:
    match Path(path).suffix.lower():
        case ".json":
            return _read_json_deck(path)
        case ".txt" | ".tsv" | ".csv":
            return _read_text_deck(path)
        case ".apkg":
            return _read_package(path)
        case suffix:
            raise ValueError(f"unsupported deck file type {suffix!r}: {path}")


def _read_package(path: str) -> Deck:
    with open_scratch_collection() as collection:
        import_package(collection, path)
        notes = read_notes(collection)
    return Deck(header={}, header_lines=[], tags_column=None, notes=notes)


def _read_json_deck(path: str) -> Deck:
    raw = load_deck_json(path)
    return Deck(
        header=raw.get("header", {}),
        header_lines=raw.get("header_lines", []),
        tags_column=raw.get("tags_column"),
        notes=load_notes(raw["notes"]),
    )


def load_notes(notes: list[NoteJson]) -> list[Note]:
    return [_load_note(index, note) for index, note in enumerate(notes)]


def _load_note(index: int, raw: NoteJson) -> Note:
    return Note(
        index=raw.get("index", index),
        fields=tuple(raw["fields"]),
        tags=tuple(raw["tags"]),
        guid=raw.get("guid"),
        notetype=raw.get("notetype"),
        deck=raw.get("deck"),
    )


def _read_text_deck(path: str) -> Deck:
    with open(path, encoding="utf-8-sig", newline="") as deck_file:
        lines = deck_file.readlines()
    header_lines = [line.rstrip("\n") for line in takewhile(_is_directive, lines)]
    header = _parse_header(header_lines)
    columns = parse_columns(header)
    rows = _parse_rows("".join(lines[len(header_lines) :]), get_delimiter(header))
    notes = [_parse_note(index, row, columns) for index, row in enumerate(rows)]
    return Deck(header, header_lines, columns.get("tags"), notes)


def _is_directive(line: str) -> bool:
    return line.startswith("#")


def _parse_header(header_lines: list[str]) -> dict[str, str]:
    parts = [line[1:].partition(":") for line in header_lines]
    return {key.strip().lower(): value.strip() for key, colon, value in parts if colon}


def _parse_rows(body: str, delimiter: str) -> list[list[str]]:
    rows = csv.reader(io.StringIO(body), delimiter=delimiter)
    return [row for row in rows if any(cell.strip() for cell in row)]


def _parse_note(index: int, row: list[str], columns: dict[str, int]) -> Note:
    cells = dict(enumerate(row, start=1))
    values = {name: cells.pop(position, "") for name, position in columns.items()}
    return Note(
        index=index,
        fields=tuple(cells.values()),
        tags=tuple(values.get("tags", "").split()),
        guid=values.get("guid") or None,
        notetype=values.get("notetype") or None,
        deck=values.get("deck") or None,
    )
