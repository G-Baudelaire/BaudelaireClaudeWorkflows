from typing import cast

from anki.collection import Collection
from anki.notes import Note as AnkiNote

from ..decks.note import Note


def read_notes(collection: Collection) -> list[Note]:
    found = [collection.get_note(note_id) for note_id in collection.find_notes("")]
    return [_read_note(index, note) for index, note in enumerate(found)]


def get_notetype_name(note: AnkiNote) -> str:
    notetype = note.note_type()
    if notetype is None:
        raise RuntimeError(f"note {note.id} has no note type")
    return cast(str, notetype["name"])


def get_deck_name(note: AnkiNote) -> str:
    return note.col.decks.name(note.cards()[0].current_deck_id())


def _read_note(index: int, note: AnkiNote) -> Note:
    return Note(
        index=index,
        fields=tuple(note.fields),
        tags=tuple(note.tags),
        guid=note.guid,
        notetype=get_notetype_name(note),
        deck=get_deck_name(note),
    )
