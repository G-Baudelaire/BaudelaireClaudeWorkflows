from pathlib import Path

import pytest
from anki.collection import Collection
from flash_cards.anki_utilities.build_apkg import (
    build,
    install,
    load_notetypes,
    verify,
)
from flash_cards.anki_utilities.deck_json import load_deck_json
from flash_cards.anki_utilities.note_type import NoteType

DATA = Path(__file__).parent / "data"


def test_note_type_enum_matches_notetypes_json() -> None:
    assert set(load_notetypes()) == set(NoteType)


@pytest.mark.parametrize("kind", NoteType)
def test_installs_note_types_with_their_canonical_ids(
    tmp_path: Path, kind: NoteType
) -> None:
    spec = load_notetypes()[kind]
    collection = Collection(str(tmp_path / "test.anki2"))
    installed = install(collection, spec)
    assert installed["id"] == spec["id"]
    assert collection.models.field_names(installed) == spec["fields"]
    assert install(collection, spec) == installed
    collection.close()


def test_build_then_verify(tmp_path: Path) -> None:
    out = tmp_path / "deck.apkg"
    deck = load_deck_json(DATA / "build_deck.json")

    built = build(deck, str(out), "Test::Base")
    assert built == {
        "notes": 2,
        "cards": 2,
        "deck": "Test::Base",
        "basic": 1,
        "cloze": 1,
    }

    assert verify(str(out)) == {
        "notes": 2,
        "cards": 2,
        "decks": {"Test::Base": 2},
        "notetypes": ["Basic (skill: front/back/extra)", "Cloze (skill)"],
        "untagged": 0,
        "cloze_render_ok": True,
    }
