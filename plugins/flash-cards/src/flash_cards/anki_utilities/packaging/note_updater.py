from dataclasses import dataclass, field
from typing import cast, final

from anki.collection import Collection
from anki.models import NotetypeDict
from anki.notes import Note

from ..anki_collection.note_reader import get_deck_name, get_notetype_name
from ..decks.deck_json import NoteJson
from ..notetypes.notetype_converter import NotetypeConverter
from ..notetypes.notetype_resolver import NotetypeResolver
from ..notetypes.notetype_specs import strip_converted
from .field_mapper import convert_fields, merge_fields
from .note_adder import NoteAdder
from .note_narrator import NoteNarrator


@dataclass
class Changes:
    added: list[Note] = field(default_factory=list)
    updated: list[Note] = field(default_factory=list)
    unchanged: int = 0
    replaced: list[Note] = field(default_factory=list)
    moves: list[tuple[str, Note]] = field(default_factory=list)
    conversions: dict[str, str] = field(default_factory=dict)

    @property
    def packaged(self) -> list[Note]:
        return [*self.added, *self.updated]


@final
class NoteUpdater:
    def __init__(self, collection: Collection, default_deck: str | None) -> None:
        found = [collection.get_note(note_id) for note_id in collection.find_notes("")]
        self.changes = Changes()
        self._collection = collection
        self._existing = {note.guid: note for note in found}
        self._adder = NoteAdder(collection, default_deck)
        self._narrator = NoteNarrator(collection)

    def apply(self, source: NoteJson) -> None:
        guid = source.get("guid")
        if not guid:
            self.changes.added.append(self._adder.add(source))
            return
        note = self._existing[guid]
        if target := self._find_new_type(note, source):
            self._change_type(note, source, target)
        else:
            self._save(note, source, merge_fields(note, source["fields"]))

    def _find_new_type(self, note: Note, source: NoteJson) -> NotetypeDict | None:
        name = source.get("notetype")
        if not name:
            return None
        target = NotetypeResolver(self._collection).resolve(name)
        current = get_notetype_name(note)
        same = target["name"] in (current, strip_converted(current))
        return None if same else target

    def _change_type(self, note: Note, source: NoteJson, target: NotetypeDict) -> None:
        fields = convert_fields(note, source["fields"], target)
        if cast(NotetypeDict, note.note_type())["type"] != target["type"]:
            self._replace(note, source, fields)
            return
        before = dict(note.items())
        converted = NotetypeConverter(self._collection).convert(note, target)
        self.changes.conversions[get_notetype_name(converted)] = target["name"]
        self._write(converted, source, fields, before)

    def _replace(self, note: Note, source: NoteJson, fields: list[str]) -> None:
        deck = source.get("deck") or get_deck_name(note)
        new: NoteJson = {**source, "fields": fields, "deck": deck, "guid": ""}
        self.changes.added.append(self._adder.add(new))
        self.changes.replaced.append(note)

    def _save(self, note: Note, source: NoteJson, fields: list[str]) -> None:
        if fields == note.fields and set(source["tags"]) == set(note.tags):
            self.changes.unchanged += 1
            self._note_move(note, source)
        else:
            self._write(note, source, fields, dict(note.items()))

    def _write(
        self, note: Note, source: NoteJson, fields: list[str], before: dict[str, str]
    ) -> None:
        note.fields, note.tags = fields, list(source["tags"])
        self._narrator.renew(note, before)
        _ = self._collection.update_note(note)
        self.changes.updated.append(note)
        self._note_move(note, source)

    def _note_move(self, note: Note, source: NoteJson) -> None:
        deck = source.get("deck")
        if deck and deck != get_deck_name(note):
            self.changes.moves.append((deck, note))
