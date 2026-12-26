from typing import final

from anki.collection import Collection
from anki.decks import DeckId
from anki.notes import Note

from ..decks.deck_json import NoteJson
from ..decks.note import has_numbered_cloze
from ..notetypes.note_type import NoteType
from ..notetypes.notetype_resolver import NotetypeResolver
from .note_narrator import NoteNarrator


@final
class NoteAdder:
    def __init__(self, collection: Collection, default_deck: str | None) -> None:
        self._collection = collection
        self._default_deck = default_deck
        self._resolver = NotetypeResolver(collection)
        self._narrator = NoteNarrator(collection)

    def add(self, source: NoteJson) -> Note:
        deck_id = self._find_deck(source)
        note = self._collection.new_note(self._resolver.resolve(pick_notetype(source)))
        values = source["fields"][: len(note.fields)]
        note.fields[: len(values)] = values
        note.tags = list(source.get("tags", []))
        note.guid = source.get("guid") or note.guid
        self._narrator.narrate(note)
        _ = self._collection.add_note(note, deck_id)
        return note

    def _find_deck(self, source: NoteJson) -> DeckId:
        name = source.get("deck") or self._default_deck
        if not name:
            front = "".join(source["fields"][:1])
            raise ValueError(f"no deck for new note {front!r}: set one or pass --deck")
        deck_id = self._collection.decks.id(name)
        if deck_id is None:
            raise RuntimeError(f"deck {name!r} was not created")
        return deck_id


def pick_notetype(note: NoteJson) -> str:
    if name := note.get("notetype"):
        return name
    front = "".join(note["fields"][:1])
    is_cloze = note.get("cloze") or has_numbered_cloze(front)
    return NoteType.CLOZE if is_cloze else NoteType.BASIC
