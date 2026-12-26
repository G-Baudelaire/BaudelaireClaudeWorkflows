from typing import cast

from anki.models import NotetypeDict
from anki.notes import Note


def merge_fields(note: Note, values: list[str]) -> list[str]:
    width = len(note.fields)
    if any(values[width:]):
        raise ValueError(f"note {note.guid} has more than its type's {width} fields")
    return [*values[:width], *note.fields[len(values) :]]


def convert_fields(note: Note, values: list[str], target: NotetypeDict) -> list[str]:
    names = [field["name"] for field in cast(list[dict[str, str]], target["flds"])]
    if values == note.fields:
        return _match_by_name(note, names)
    if len(values) != len(names):
        raise ValueError(
            f"note {note.guid} changes type: give all of its new fields, {names}"
        )
    return values


def _match_by_name(note: Note, names: list[str]) -> list[str]:
    old = dict(note.items())
    if lost := [name for name, text in old.items() if text and name not in names]:
        raise ValueError(
            f"note {note.guid} would lose {lost}: give all of its new fields, {names}"
        )
    return [old.get(name, "") for name in names]
