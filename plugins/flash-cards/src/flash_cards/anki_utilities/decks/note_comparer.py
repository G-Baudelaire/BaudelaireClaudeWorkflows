from typing import TypedDict

from .note import Note
from .note_index import Match, NoteIndex, is_korean_vocab


class NoteLabel(TypedDict):
    index: int
    guid: str | None
    front: str
    back: str


class MatchLabel(NoteLabel):
    sides: list[str]


class MatchReport(TypedDict):
    note: NoteLabel
    matches: list[MatchLabel]


class ComparisonReport(TypedDict):
    new: list[NoteLabel]
    duplicates: list[MatchReport]
    clashes: list[MatchReport]
    skipped: int


def compare_notes(notes: list[Note], existing: list[Note]) -> ComparisonReport:
    index, skipped = NoteIndex(existing), _count_skipped(notes, existing)
    report = ComparisonReport(new=[], duplicates=[], clashes=[], skipped=skipped)
    for note in notes:
        _sort_note(note, index.find_matches(note), report)
        index.add(note)
    return report


def _count_skipped(notes: list[Note], existing: list[Note]) -> int:
    kinds = {is_korean_vocab(note) for note in notes}
    return sum(is_korean_vocab(note) not in kinds for note in existing)


def _sort_note(note: Note, matches: list[Match], report: ComparisonReport) -> None:
    if not matches:
        report["new"].append(label_note(note))
    elif any(match.is_duplicate for match in matches):
        report["duplicates"].append(report_matches(note, matches))
    else:
        report["clashes"].append(report_matches(note, matches))


def report_matches(note: Note, matches: list[Match]) -> MatchReport:
    labels: list[MatchLabel] = [
        {**label_note(match.note), "sides": list(match.sides)} for match in matches
    ]
    return {"note": label_note(note), "matches": labels}


def label_note(note: Note) -> NoteLabel:
    return {
        "index": note.index,
        "guid": note.guid,
        "front": note.front,
        "back": note.second_field,
    }
