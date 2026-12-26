import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import final

from ..notetypes.note_type import NoteType
from ..notetypes.notetype_specs import asks_both_sides, identify_notetype
from .note import Note

type Key = tuple[bool, str, str]


@dataclass(frozen=True)
class Match:
    note: Note
    sides: tuple[str, ...]
    is_duplicate: bool


@final
class NoteIndex:
    def __init__(self, notes: Iterable[Note] = ()) -> None:
        self._notes: defaultdict[Key, list[Note]] = defaultdict(list)
        for note in notes:
            self.add(note)

    def add(self, note: Note) -> None:
        for key in _build_keys(note):
            self._notes[key].append(note)

    def find_matches(self, note: Note) -> list[Match]:
        keys = _build_keys(note)
        shared: defaultdict[Note, list[str]] = defaultdict(list)
        for key in keys:
            for other in self._find_others(key, note):
                shared[other].append(key[1])
        return [
            Match(other, tuple(sides), len(sides) == len(keys))
            for other, sides in shared.items()
        ]

    def _find_others(self, key: Key, note: Note) -> list[Note]:
        return [other for other in self._notes.get(key, []) if not _same(note, other)]


def is_korean_vocab(note: Note) -> bool:
    return identify_notetype(note.notetype) is NoteType.KOREAN_VOCAB


def _build_keys(note: Note) -> list[Key]:
    sides = {"front": note.front}
    if asks_both_sides(note.notetype):
        sides["back"] = note.second_field
    texts = {side: _normalise(text) for side, text in sides.items()}
    return [(is_korean_vocab(note), side, text) for side, text in texts.items() if text]


def _normalise(text: str) -> str:
    return re.sub(r"[?.!:]+$", "", re.sub(r"\s+", "", text.lower()))


def _same(note: Note, other: Note) -> bool:
    return note is other or (note.guid is not None and note.guid == other.guid)
