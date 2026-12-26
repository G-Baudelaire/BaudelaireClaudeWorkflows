from collections.abc import Iterable
from pathlib import Path

from anki.collection import Collection, ExportAnkiPackageOptions, NoteIdsLimit
from anki.notes import Note


def export_notes(collection: Collection, notes: Iterable[Note], path: str) -> None:
    Path(path).unlink(missing_ok=True)
    options = ExportAnkiPackageOptions(
        with_scheduling=False, with_media=True, legacy=False, with_deck_configs=False
    )
    limit = NoteIdsLimit([note.id for note in notes])
    _ = collection.export_anki_package(out_path=path, options=options, limit=limit)
