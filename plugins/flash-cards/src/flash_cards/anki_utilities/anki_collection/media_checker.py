from collections.abc import Iterable

from anki.collection import Collection
from anki.notes import Note


def count_missing_media(collection: Collection, notes: Iterable[Note]) -> int:
    files: set[str] = set()
    for note in notes:
        files.update(collection.media.files_in_str(note.mid, " ".join(note.fields)))
    return sum(not collection.media.have(file) for file in files)
