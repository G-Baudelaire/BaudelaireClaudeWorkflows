from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict

from anki.collection import (
    Collection,
    ImportAnkiPackageOptions,
    ImportAnkiPackageRequest,
)
from anki.import_export_pb2 import ImportResponse
from anki.notes import NoteId

from ..anki_collection.collection_snapshot import SnapshotTaker
from ..anki_collection.media_checker import count_missing_media
from ..anki_collection.scratch_collection import open_scratch_collection
from .snapshot_comparer import SnapshotComparer


class RehearsalReport(TypedDict):
    new: int
    updated: int
    duplicate: int
    problems: list[str]


def rehearse_import(
    collection_path: str, package_path: str, merge_notetypes: bool = False
) -> RehearsalReport:
    with open_scratch_collection(Path(collection_path)) as collection:
        snapshots = SnapshotTaker(collection)
        before = snapshots.take()
        log = _import_package(collection, package_path, merge_notetypes)
        updated = frozenset(_get_note_ids(log.updated))
        comparer = SnapshotComparer(before, snapshots.take(), updated)
        problems = [*_find_import_problems(collection, log), *comparer.find_problems()]
    return _build_report(log, problems)


def _import_package(
    collection: Collection, package_path: str, merge_notetypes: bool
) -> ImportResponse.Log:
    options = ImportAnkiPackageOptions(
        merge_notetypes=merge_notetypes, with_scheduling=False
    )
    request = ImportAnkiPackageRequest(package_path=package_path, options=options)
    return collection.import_anki_package(request).log


def _find_import_problems(collection: Collection, log: ImportResponse.Log) -> list[str]:
    imported = _get_note_ids([*log.new, *log.updated])
    notes = [collection.get_note(NoteId(note_id)) for note_id in imported]
    counts = {
        "note(s) skipped: note type conflict": len(log.conflicting),
        "note(s) skipped: note type missing": len(log.missing_notetype),
        "media file(s) missing from the package": count_missing_media(
            collection, notes
        ),
    }
    return [f"{count} {problem}" for problem, count in counts.items() if count]


def _get_note_ids(notes: Iterable[ImportResponse.Note]) -> list[int]:
    return [note.id.nid for note in notes]


def _build_report(log: ImportResponse.Log, problems: list[str]) -> RehearsalReport:
    return {
        "new": len(log.new),
        "updated": len(log.updated),
        "duplicate": len(log.duplicate),
        "problems": problems,
    }
