from pathlib import Path

import pytest
from flash_cards.anki_utilities.decks.deck_json import (
    DeckJson,
    NoteJson,
    load_deck_json,
)
from flash_cards.anki_utilities.decks.deck_reader import read_deck
from flash_cards.anki_utilities.packaging.package_builder import build
from flash_cards.anki_utilities.packaging.package_verifier import verify

DATA = Path(__file__).parent / "data"
BUILT = {"notes": 2, "cards": 2, "deck": "Test::Base", "basic": 1, "cloze": 1}
VERIFIED = {
    "notes": 2,
    "cards": 2,
    "decks": {"Test::Base": 2},
    "notetypes": ["Basic (skill: front/back/extra)", "Cloze (skill)"],
    "untagged": 0,
    "cloze_render_ok": True,
    "missing_media": 0,
}
BASIC_NOTE: NoteJson = {"fields": ["front", "back"], "tags": ["tag"]}


@pytest.fixture
def package(tmp_path: Path) -> str:
    return str(tmp_path / "deck.apkg")


def test_build_then_verify(package: str) -> None:
    deck = load_deck_json(DATA / "build_deck.json")
    assert build(deck, package, "Test::Base") == BUILT
    assert verify(package) == VERIFIED


def test_builds_a_bare_list_of_notes(package: str) -> None:
    assert build([BASIC_NOTE], package) == {
        "notes": 1,
        "cards": 1,
        "deck": "Imported",
        "basic": 1,
        "cloze": 0,
    }


@pytest.mark.parametrize(
    ("override", "expected"), [(None, "From JSON"), ("Override", "Override")]
)
def test_deck_name_argument_overrides_the_json(
    package: str, override: str | None, expected: str
) -> None:
    deck: DeckJson = {"deck": "From JSON", "notes": [BASIC_NOTE]}
    assert build(deck, package, override)["deck"] == expected
    assert verify(package)["decks"] == {expected: 1}


def test_explicit_notetype_wins_over_cloze_detection(package: str) -> None:
    note: NoteJson = {
        "fields": ["{{c1::front}}", "back"],
        "tags": [],
        "notetype": "basic_reversed",
    }
    built = build([note], package)
    assert (built["basic_reversed"], built["cloze"], built["cards"]) == (1, 0, 2)
    assert verify(package)["notetypes"] == ["Basic reversed (skill)"]


def test_cloze_flag_selects_the_cloze_type(package: str) -> None:
    note: NoteJson = {"fields": ["no blanks"], "tags": [], "cloze": True}
    assert build([note], package)["cloze"] == 1


def test_drops_fields_the_note_type_lacks(package: str) -> None:
    note: NoteJson = {"fields": ["front", "back", "extra", "surplus"], "tags": []}
    assert build([note], package)["notes"] == 1
    assert verify(package)["notes"] == 1


def test_verify_counts_untagged_notes(package: str) -> None:
    _ = build([BASIC_NOTE, {"fields": ["other", "back"], "tags": []}], package)
    assert verify(package)["untagged"] == 1


def test_keeps_guids_and_gives_each_note_its_own_deck(package: str) -> None:
    placed: NoteJson = {**BASIC_NOTE, "guid": "g1", "deck": "Own::Deck"}
    other: NoteJson = {"fields": ["other", "back"], "tags": ["tag"]}
    _ = build([placed, other], package, "Default deck")
    notes = read_deck(package).notes
    assert [note.deck for note in notes] == ["Own::Deck", "Default deck"]
    assert notes[0].guid == "g1"


@pytest.mark.parametrize(
    ("extra", "message"),
    [({"guid": "g1"}, "used by more than one"), ({"notetype": "Basic"}, "unknown")],
)
def test_rejects_notes_it_cannot_package(
    package: str, extra: NoteJson, message: str
) -> None:
    note: NoteJson = {**BASIC_NOTE, **extra}
    with pytest.raises(ValueError, match=message):
        _ = build([note, note], package)


def test_replaces_an_existing_package(package: str) -> None:
    _ = Path(package).write_text("stale")
    _ = build([BASIC_NOTE], package)
    assert verify(package)["notes"] == 1
