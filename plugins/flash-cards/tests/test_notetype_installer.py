from typing import cast

import pytest
from flash_cards.anki_utilities.anki_collection.scratch_collection import (
    open_scratch_collection,
)
from flash_cards.anki_utilities.notetypes.note_type import NoteType
from flash_cards.anki_utilities.notetypes.notetype_installer import NotetypeInstaller
from flash_cards.anki_utilities.notetypes.notetype_specs import load_notetypes


def test_note_type_enum_matches_notetypes_json() -> None:
    assert set(load_notetypes()) == set(NoteType)


@pytest.mark.parametrize("kind", NoteType)
def test_installs_note_types_with_their_canonical_ids(kind: NoteType) -> None:
    spec = load_notetypes()[kind]
    with open_scratch_collection() as collection:
        installer = NotetypeInstaller(collection)
        installed = installer.install(spec)
        assert installed["id"] == spec["id"]
        assert collection.models.field_names(installed) == spec["fields"]
        assert installer.install(spec) == installed


def test_korean_vocab_keeps_the_ids_of_the_existing_deck() -> None:
    spec = load_notetypes()[NoteType.KOREAN_VOCAB]
    with open_scratch_collection() as collection:
        installed = NotetypeInstaller(collection).install(spec)
    fields = cast(list[dict[str, int]], installed["flds"])
    templates = cast(list[dict[str, int]], installed["tmpls"])
    template_ids = [template.get("id") for template in spec["templates"]]
    assert [field["id"] for field in fields] == spec.get("field_ids")
    assert [template["id"] for template in templates] == template_ids
