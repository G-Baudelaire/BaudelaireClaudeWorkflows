import csv
import io
from itertools import takewhile
from pathlib import Path

from .deck import Deck, get_delimiter
from .deck_json import NoteJson, load_deck_json
from .protocols import Note


def read_deck(path: str) -> Deck:
    match Path(path).suffix.lower():
        case ".json":
            return _read_json_deck(path)
        case ".txt" | ".tsv" | ".csv":
            return _read_text_deck(path)
        case suffix:
            raise ValueError(f"unsupported deck file type {suffix!r}: {path}")


def _read_json_deck(path: str) -> Deck:
    raw = load_deck_json(path)
    return Deck(
        header=raw.get("header", {}),
        header_lines=raw.get("header_lines", []),
        tags_column=raw.get("tags_column"),
        notes=[_load_note(index, note) for index, note in enumerate(raw["notes"])],
    )


def _load_note(index: int, raw: NoteJson) -> Note:
    return Note(raw.get("index", index), tuple(raw["fields"]), tuple(raw["tags"]))


def _read_text_deck(path: str) -> Deck:
    with open(path, encoding="utf-8-sig", newline="") as deck_file:
        lines = deck_file.readlines()
    header_lines = [line.rstrip("\n") for line in takewhile(_is_directive, lines)]
    header = _parse_header(header_lines)
    tags_column = _parse_tags_column(header)
    rows = _parse_rows("".join(lines[len(header_lines) :]), get_delimiter(header))
    notes = [_parse_note(index, row, tags_column) for index, row in enumerate(rows)]
    return Deck(header, header_lines, tags_column, notes)


def _is_directive(line: str) -> bool:
    return line.startswith("#")


def _parse_header(header_lines: list[str]) -> dict[str, str]:
    parts = [line[1:].partition(":") for line in header_lines]
    return {key.strip().lower(): value.strip() for key, colon, value in parts if colon}


def _parse_tags_column(header: dict[str, str]) -> int | None:
    value = header.get("tags column", "")
    return int(value) if value.isdigit() else None


def _parse_rows(body: str, delimiter: str) -> list[list[str]]:
    rows = csv.reader(io.StringIO(body), delimiter=delimiter)
    return [row for row in rows if any(cell.strip() for cell in row)]


def _parse_note(index: int, row: list[str], tags_column: int | None) -> Note:
    if not tags_column or len(row) < tags_column:
        return Note(index, tuple(row), ())
    fields = (*row[: tags_column - 1], *row[tags_column:])
    return Note(index, fields, tuple(row[tags_column - 1].split()))
