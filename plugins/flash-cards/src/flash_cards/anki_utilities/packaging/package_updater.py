from pathlib import Path

from anki.collection import Collection

from ..anki_collection.note_reader import read_notes
from ..anki_collection.package_exporter import export_notes
from ..anki_collection.package_importer import import_package
from ..anki_collection.scratch_collection import open_scratch_collection
from ..decks.deck_json import DeckJson, NoteJson
from ..decks.deck_reader import load_notes
from ..decks.note import Note
from ..decks.note_index import Match
from .identity_checks import (
    check_lost_guids,
    check_repeated_guids,
    check_unknown_guids,
    match_new_notes,
)
from .note_updater import Changes, NoteUpdater
from .update_report import UpdateReport, build_report


def update(
    deck: DeckJson | list[NoteJson],
    base_path: str,
    out_path: str,
    deck_name: str | None = None,
) -> UpdateReport:
    if Path(base_path).resolve() == Path(out_path).resolve():
        raise ValueError("the output would overwrite the base deck")
    data: DeckJson = {"notes": deck} if isinstance(deck, list) else deck
    with open_scratch_collection() as collection:
        import_package(collection, base_path)
        base = read_notes(collection)
        matches = _check_notes(data["notes"], base)
        changes = _apply(collection, data["notes"], deck_name or data.get("deck"))
        _save(collection, changes, out_path)
        return build_report(changes, _find_left_out(data["notes"], base), matches)


def _check_notes(
    sources: list[NoteJson], base: list[Note]
) -> list[tuple[Note, list[Match]]]:
    check_repeated_guids(sources)
    notes = load_notes(sources)
    check_unknown_guids(notes, base)
    matches = match_new_notes(notes, base)
    check_lost_guids(matches)
    return matches


def _apply(
    collection: Collection, notes: list[NoteJson], deck_name: str | None
) -> Changes:
    updater = NoteUpdater(collection, deck_name)
    for note in notes:
        updater.apply(note)
    return updater.changes


def _save(collection: Collection, changes: Changes, out_path: str) -> None:
    if changes.packaged:
        export_notes(collection, changes.packaged, out_path)
    else:
        Path(out_path).unlink(missing_ok=True)


def _find_left_out(sources: list[NoteJson], base: list[Note]) -> list[Note]:
    kept = {source.get("guid") for source in sources}
    return [note for note in base if note.guid not in kept]
