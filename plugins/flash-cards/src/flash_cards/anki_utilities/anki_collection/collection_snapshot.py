from dataclasses import dataclass
from typing import cast, final

from anki.collection import Collection
from anki.consts import MODEL_CLOZE
from anki.dbproxy import DBProxy
from anki.models import NotetypeDict, NotetypeId

NOTE_QUERY = "select id, mid, flds, tags from notes"
CARD_QUERY = """
select cards.id, nid, mid, ord, did, type, queue, due, ivl, factor, reps, lapses,
       left, cards.data
from cards join notes on notes.id = cards.nid
"""
REVIEW_QUERY = "select count() from revlog"


@dataclass(frozen=True)
class NoteState:
    notetype_id: int
    fields: dict[int | str, str]
    tags: frozenset[str]


@dataclass(frozen=True)
class CardState:
    note_id: int
    template: int
    schedule: tuple[object, ...]


@dataclass(frozen=True)
class CollectionSnapshot:
    notes: dict[int, NoteState]
    cards: dict[int, CardState]
    notetypes: frozenset[str]
    review_count: int


@final
class SnapshotTaker:
    def __init__(self, collection: Collection) -> None:
        if collection.db is None:
            raise RuntimeError("the collection is closed")
        self._database: DBProxy = collection.db
        self._models = collection.models

    def take(self) -> CollectionSnapshot:
        return CollectionSnapshot(
            notes=self._read_notes(),
            cards=self._read_cards(),
            notetypes=frozenset(
                notetype.name for notetype in self._models.all_names_and_ids()
            ),
            review_count=cast(int, self._database.scalar(REVIEW_QUERY)),
        )

    def _read_notes(self) -> dict[int, NoteState]:
        rows = cast(list[tuple[int, int, str, str]], self._database.all(NOTE_QUERY))
        return {
            note_id: NoteState(
                notetype_id=notetype_id,
                fields=self._read_fields(notetype_id, values),
                tags=frozenset(tags.split()),
            )
            for note_id, notetype_id, values, tags in rows
        }

    def _read_fields(self, notetype_id: int, values: str) -> dict[int | str, str]:
        notetype = self._get_notetype(notetype_id)
        fields = cast(list[dict[str, int | str]], notetype["flds"])
        keys = [field.get("id") or field["name"] for field in fields]
        return dict(zip(keys, values.split("\x1f"), strict=True))

    def _read_cards(self) -> dict[int, CardState]:
        rows = cast(list[list[int]], self._database.all(CARD_QUERY))
        return {
            card_id: CardState(
                note_id=note_id,
                template=self._identify_template(notetype_id, position),
                schedule=tuple(schedule),
            )
            for card_id, note_id, notetype_id, position, *schedule in rows
        }

    def _identify_template(self, notetype_id: int, position: int) -> int:
        notetype = self._get_notetype(notetype_id)
        if notetype["type"] == MODEL_CLOZE:
            return position
        templates = cast(list[dict[str, int]], notetype["tmpls"])
        return templates[position].get("id") or position

    def _get_notetype(self, notetype_id: int) -> NotetypeDict:
        notetype = self._models.get(NotetypeId(notetype_id))
        if notetype is None:
            raise RuntimeError(f"note type {notetype_id} is missing")
        return notetype
