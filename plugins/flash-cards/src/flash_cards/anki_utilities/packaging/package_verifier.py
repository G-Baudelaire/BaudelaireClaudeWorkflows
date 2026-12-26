from typing import TypedDict, cast

from anki.collection import Collection
from anki.decks import DeckId
from anki.notes import Note

from ..anki_collection.media_checker import count_missing_media
from ..anki_collection.note_reader import get_notetype_name
from ..anki_collection.package_importer import import_package
from ..anki_collection.scratch_collection import open_scratch_collection
from ..decks.note import has_numbered_cloze


class VerifyReport(TypedDict):
    notes: int
    cards: int
    decks: dict[str, int]
    notetypes: list[str]
    untagged: int
    cloze_render_ok: bool
    missing_media: int


def verify(path: str) -> VerifyReport:
    with open_scratch_collection() as collection:
        import_package(collection, path)
        return _build_report(collection)


def _build_report(collection: Collection) -> VerifyReport:
    notes = [collection.get_note(note_id) for note_id in collection.find_notes("")]
    return {
        "notes": collection.note_count(),
        "cards": collection.card_count(),
        "decks": _count_cards_by_deck(collection),
        "notetypes": sorted({get_notetype_name(note) for note in notes}),
        "untagged": len(collection.find_notes("tag:none")),
        "cloze_render_ok": all(map(_renders_cloze, notes)),
        "missing_media": count_missing_media(collection, notes),
    }


def _count_cards_by_deck(collection: Collection) -> dict[str, int]:
    counts = {
        deck.name: cast(int, collection.decks.card_count([DeckId(deck.id)], False))
        for deck in collection.decks.all_names_and_ids()
    }
    return {name: count for name, count in counts.items() if count}


def _renders_cloze(note: Note) -> bool:
    if not has_numbered_cloze(note.fields[0]):
        return True
    return "[...]" in note.cards()[0].question()
