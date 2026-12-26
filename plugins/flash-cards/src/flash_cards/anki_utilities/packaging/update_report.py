from collections import defaultdict
from collections.abc import Iterable
from typing import TypedDict

from anki.notes import Note as AnkiNote

from ..decks.note import Note
from ..decks.note_comparer import MatchReport, NoteLabel, label_note, report_matches
from ..decks.note_index import Match
from .note_updater import Changes


class UpdateReport(TypedDict):
    new: int
    updated: int
    unchanged: int
    cards: int
    merge_notetypes: bool
    left_out: list[NoteLabel]
    clashes: list[MatchReport]
    next_steps: list[str]


def build_report(
    changes: Changes, left_out: list[Note], matches: list[tuple[Note, list[Match]]]
) -> UpdateReport:
    return {
        "new": len(changes.added),
        "updated": len(changes.updated),
        "unchanged": changes.unchanged,
        "cards": sum(len(note.cards()) for note in changes.packaged),
        "merge_notetypes": bool(changes.conversions),
        "left_out": [label_note(note) for note in left_out],
        "clashes": [report_matches(note, found) for note, found in matches if found],
        "next_steps": _list_steps(changes),
    }


def _list_steps(changes: Changes) -> list[str]:
    return [
        _describe_import(changes),
        *_describe_conversions(changes.conversions),
        *_describe_moves(changes.moves),
        *_describe_deletions(changes.replaced),
    ]


def _describe_import(changes: Changes) -> str:
    if not changes.packaged:
        return "Nothing to update: no package was written."
    if changes.conversions:
        return "Import the package with 'Merge note types' ticked."
    return "Import the package."


def _describe_conversions(conversions: dict[str, str]) -> list[str]:
    return [
        step
        for bridge, target in conversions.items()
        for step in (
            f"Find note:\"{bridge}\" and use Change Note Type to move all to '{target}'.",
            f"Only then delete the note type '{bridge}': that deletes any notes on it.",
            f"If Anki doesn't list '{target}' yet, leave '{bridge}' in place for now.",
        )
    ]


def _describe_moves(moves: list[tuple[str, AnkiNote]]) -> list[str]:
    decks: defaultdict[str, list[AnkiNote]] = defaultdict(list)
    for deck, note in moves:
        decks[deck].append(note)
    return [
        f"Importing can't move existing cards. Move these to '{deck}': {_search(notes)}"
        for deck, notes in decks.items()
    ]


def _describe_deletions(replaced: list[AnkiNote]) -> list[str]:
    if not replaced:
        return []
    return [f"New notes replace these, so delete them: {_search(replaced)}"]


def _search(notes: Iterable[AnkiNote]) -> str:
    return f"nid:{','.join(str(note.id) for note in notes)}"
