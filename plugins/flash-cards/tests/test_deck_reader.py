from pathlib import Path

import pytest
from flash_cards.anki_utilities.deck import Deck
from flash_cards.anki_utilities.deck_reader import read_deck
from flash_cards.anki_utilities.protocols import Note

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


def test_reads_json_with_only_notes(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    _ = path.write_text('{"notes": [{"fields": ["a", "b"], "tags": ["t"]}]}')
    assert read_deck(str(path)) == Deck({}, [], None, [Note(0, ("a", "b"), ("t",))])


def test_rejects_unknown_file_types() -> None:
    with pytest.raises(ValueError, match=r"unsupported deck file type '\.apkg'"):
        _ = read_deck("deck.apkg")
