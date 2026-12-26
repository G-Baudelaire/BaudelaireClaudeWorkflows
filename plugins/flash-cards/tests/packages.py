from anki.collection import Collection, ExportAnkiPackageOptions
from anki.notes import Note

EXPORT = ExportAnkiPackageOptions(
    with_scheduling=False, with_media=True, legacy=False, with_deck_configs=False
)


def add_note(
    collection: Collection, notetype: str, deck: str, guid: str, fields: list[str]
) -> Note:
    model, deck_id = collection.models.by_name(notetype), collection.decks.id(deck)
    assert model and deck_id
    note = collection.new_note(model)
    note.fields[: len(fields)] = fields
    note.tags, note.guid = ["t"], guid
    _ = collection.add_note(note, deck_id)
    return note


def export_everything(collection: Collection, path: str) -> None:
    _ = collection.export_anki_package(out_path=path, options=EXPORT, limit=None)
