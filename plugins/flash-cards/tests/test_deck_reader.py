from pathlib import Path

import pytest
from flash_cards.anki_utilities.anki_collection.scratch_collection import (
    open_scratch_collection,
)
from flash_cards.anki_utilities.decks.deck import Deck
from flash_cards.anki_utilities.decks.deck_reader import read_deck
from flash_cards.anki_utilities.decks.note import Note
from packages import add_note, export_everything

HEADER = "#separator:tab\n#html:true\n#tags column:3\n"
TEXT = HEADER + '사과\t"an ""apple""\nred"\tkorean::food noun\n물\twater\t\n'


def test_reads_text_deck(tmp_path: Path) -> None:
    path = tmp_path / "deck.txt"
    _ = path.write_text(TEXT, encoding="utf-8")
    deck = read_deck(str(path))
    assert deck.header == {"separator": "tab", "html": "true", "tags column": "3"}
    assert deck.header_lines == HEADER.splitlines()
    assert deck.tags_column == 3
    assert deck.notes == [
        Note(0, ("사과", 'an "apple"\nred'), ("korean::food", "noun")),
        Note(1, ("물", "water"), ()),
    ]


@pytest.mark.parametrize(
    "name, text",
    [
        ("bom.txt", "\ufefffront\tback\n"),
        ("blank_rows.tsv", "front\tback\n\n\t\n"),
        ("comma.csv", "#separator:comma\nfront,back\n"),
        ("pipe.txt", "#separator:Pipe\nfront|back\n"),
        ("literal.txt", "#separator:~\nfront~back\n"),
        ("unknown.txt", "#separator:unknown\nfront\tback\n"),
        ("bad_tags.txt", "#tags column:x\nfront\tback\n"),
        ("short_row.txt", "#tags column:3\nfront\tback\n"),
    ],
)
def test_reads_text_variants(tmp_path: Path, name: str, text: str) -> None:
    path = tmp_path / name
    _ = path.write_text(text, encoding="utf-8")
    assert read_deck(str(path)).notes == [Note(0, ("front", "back"), ())]


def test_reads_tags_from_a_middle_column(tmp_path: Path) -> None:
    path = tmp_path / "deck.txt"
    _ = path.write_text("#tags column:2\nfront\ta b\tback\n", encoding="utf-8")
    assert read_deck(str(path)).notes == [Note(0, ("front", "back"), ("a", "b"))]


def test_lifts_identity_columns_out_of_the_fields(tmp_path: Path) -> None:
    path = tmp_path / "deck.txt"
    header = "#guid column:1\n#notetype column:2\n#deck column:3\n#tags column:6\n"
    _ = path.write_text(f'{header}"#g1"\tBasic\tD::E\tfront\tback\ta b\n')
    deck = read_deck(str(path))
    assert deck.notes == [
        Note(0, ("front", "back"), ("a", "b"), "#g1", "Basic", "D::E")
    ]
    assert deck.columns == {"guid": 1, "notetype": 2, "deck": 3, "tags": 6}


def test_reads_json_with_only_notes(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    _ = path.write_text('{"notes": [{"fields": ["a", "b"], "tags": ["t"]}]}')
    assert read_deck(str(path)) == Deck({}, [], None, [Note(0, ("a", "b"), ("t",))])


def test_rejects_unknown_file_types() -> None:
    with pytest.raises(ValueError, match=r"unsupported deck file type '\.pdf'"):
        _ = read_deck("deck.pdf")


def test_reads_every_note_in_a_package(tmp_path: Path) -> None:
    path = str(tmp_path / "deck.apkg")
    with open_scratch_collection() as collection:
        _ = add_note(collection, "Basic", "K::One", "g1", ["front", "back"])
        _ = add_note(collection, "Cloze", "K::Two", "g2", ["{{c1::a}}", ""])
        export_everything(collection, path)
    assert read_deck(path).notes == [
        Note(0, ("front", "back"), ("t",), "g1", "Basic", "K::One"),
        Note(1, ("{{c1::a}}", ""), ("t",), "g2", "Cloze", "K::Two"),
    ]


def test_names_a_missing_package(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no package at"):
        _ = read_deck(str(tmp_path / "gone.apkg"))
