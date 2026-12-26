from collections import Counter

from ..anki_collection.package_exporter import export_notes
from ..anki_collection.package_importer import rename_stock_notetypes
from ..anki_collection.scratch_collection import open_scratch_collection
from ..decks.deck_json import DeckJson, NoteJson
from ..notetypes.note_type import NoteType
from ..notetypes.notetype_specs import identify_notetype
from .identity_checks import check_repeated_guids
from .note_adder import NoteAdder, pick_notetype


def build(
    deck: DeckJson | list[NoteJson], out_path: str, deck_name: str | None = None
) -> dict[str, int | str]:
    data: DeckJson = {"notes": deck} if isinstance(deck, list) else deck
    name = deck_name or data.get("deck") or "Imported"
    check_repeated_guids(data["notes"])
    cards = _package_notes(data["notes"], out_path, name)
    counts = _count_kinds(data["notes"])
    return {"notes": len(data["notes"]), "cards": cards, "deck": name, **counts}


def _package_notes(sources: list[NoteJson], out_path: str, deck_name: str) -> int:
    with open_scratch_collection() as collection:
        rename_stock_notetypes(collection)
        adder = NoteAdder(collection, deck_name)
        notes = [adder.add(source) for source in sources]
        export_notes(collection, notes, out_path)
        return sum(len(note.cards()) for note in notes)


def _count_kinds(notes: list[NoteJson]) -> dict[str, int]:
    kinds = Counter(str(identify_notetype(pick_notetype(note))) for note in notes)
    return {NoteType.BASIC: 0, NoteType.CLOZE: 0, **kinds}
