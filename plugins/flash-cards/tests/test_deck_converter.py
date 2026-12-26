import json

import pytest
from flash_cards.anki_utilities.decks.deck import Deck
from flash_cards.anki_utilities.decks.deck_converter import DeckConverter
from flash_cards.anki_utilities.decks.note import Note

NOTE = Note(0, ("사과", "b"), ("t", "u"))


def test_converts_to_json() -> None:
    text = DeckConverter(Deck({"html": "true"}, ["#html:true"], 3, [NOTE])).to_json()
    assert "사과" in text
    assert json.loads(text) == {
        "header": {"html": "true"},
        "header_lines": ["#html:true"],
        "tags_column": 3,
        "notes": [{"index": 0, "fields": ["사과", "b"], "tags": ["t", "u"]}],
    }


@pytest.mark.parametrize(
    "tags_column, expected",
    [
        (None, "#separator:tab\n#html:true\n#tags column:3\n사과\tb\tt u\n"),
        (2, "#separator:tab\n#html:true\n#tags column:2\n사과\tt u\tb\n"),
        (4, "#separator:tab\n#html:true\n#tags column:4\n사과\tb\t\tt u\n"),
    ],
)
def test_adds_a_default_header_and_tags(tags_column: int | None, expected: str) -> None:
    assert DeckConverter(Deck({}, [], tags_column, [NOTE])).to_text() == expected


def test_keeps_the_original_header_and_separator() -> None:
    notes = [Note(0, ("a", "b"), ())]
    deck = Deck({"separator": "comma"}, ["#separator:comma"], None, notes)
    assert DeckConverter(deck).to_text() == "#separator:comma\na,b\n"


def test_declares_new_tags_in_an_existing_header() -> None:
    deck = Deck({}, ["#html:true"], None, [NOTE])
    expected = "#html:true\n#tags column:3\n사과\tb\tt u\n"
    assert DeckConverter(deck).to_text() == expected


IDENTIFIED = Note(0, ("a", "b"), ("t",), "#g1", "basic", "D::E")


def test_adds_identity_columns_for_notes_with_a_guid() -> None:
    text = DeckConverter(Deck({}, ["#html:true"], None, [IDENTIFIED])).to_text()
    assert text == (
        "#html:true\n#tags column:3\n#guid column:4\n"
        "#notetype column:5\n#deck column:6\n"
        "a\tb\tt\t#g1\tBasic (skill: front/back/extra)\tD::E\n"
    )


def test_leaves_identity_columns_out_without_guids() -> None:
    notes = [Note(0, ("a", "b"), ("t",), notetype="basic")]
    text = DeckConverter(Deck({}, ["#html:true"], None, notes)).to_text()
    assert text == "#html:true\n#tags column:3\na\tb\tt\n"


def test_quotes_rows_that_would_read_as_comments() -> None:
    header = {"guid column": "1"}
    notes = [Note(0, ("a", "b"), (), "#g1")]
    text = DeckConverter(Deck(header, ["#guid column:1"], None, notes)).to_text()
    assert text == '#guid column:1\n"#g1"\t"a"\t"b"\n'


def test_json_keeps_identity() -> None:
    text = DeckConverter(Deck({}, [], None, [IDENTIFIED])).to_json()
    assert json.loads(text)["notes"] == [
        {
            "index": 0,
            "fields": ["a", "b"],
            "tags": ["t"],
            "guid": "#g1",
            "notetype": "basic",
            "deck": "D::E",
        }
    ]


def test_lines_up_tags_when_notes_differ_in_length() -> None:
    notes = [Note(0, ("a", "b", "c"), ()), Note(1, ("d", "e"), ("t",))]
    text = DeckConverter(Deck({}, ["#html:true"], None, notes)).to_text()
    assert text == "#html:true\n#tags column:4\na\tb\tc\t\nd\te\t\tt\n"
