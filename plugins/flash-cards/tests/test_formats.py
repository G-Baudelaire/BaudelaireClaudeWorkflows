from pathlib import Path

import pytest
from flash_cards.anki_utilities.build_apkg import build, verify
from flash_cards.anki_utilities.deck_json import load_deck_json
from flash_cards.anki_utilities.examples import EXAMPLES
from flash_cards.anki_utilities.formats import Deck, Format
from flash_cards.anki_utilities.lint_cards import DEFAULT_CHECKS, lint
from flash_cards.anki_utilities.protocols import Note


def get_format_name(example: Format) -> str:
    return type(example).__name__


def test_every_format_has_an_example() -> None:
    assert {type(example) for example in EXAMPLES} == set(Format.__subclasses__())


@pytest.mark.parametrize("example", EXAMPLES, ids=get_format_name)
def test_example_passes_lint(example: Format) -> None:
    note = example.to_note()
    assert (
        lint(Note(0, tuple(note["fields"]), tuple(note["tags"])), DEFAULT_CHECKS) == []
    )


def test_examples_build_on_their_note_types(tmp_path: Path) -> None:
    deck, package = tmp_path / "deck.json", tmp_path / "deck.apkg"
    Deck("Examples", EXAMPLES).write(deck)

    assert build(load_deck_json(deck), str(package))["notes"] == len(EXAMPLES)
    assert verify(str(package))["notetypes"] == [
        "Basic (skill: front/back/extra)",
        "Basic reversed (skill)",
        "Cloze (skill)",
    ]
