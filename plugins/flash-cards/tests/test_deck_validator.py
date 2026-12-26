import pytest
from flash_cards.anki_utilities.decks.deck import Deck
from flash_cards.anki_utilities.decks.deck_stats import DeckStatsAggregator
from flash_cards.anki_utilities.decks.deck_validator import DeckValidator
from flash_cards.anki_utilities.decks.note import Note

HEADER = ["#html:true"]


@pytest.mark.parametrize(
    "header_lines, rows, expected",
    [
        (HEADER, [("a", "b"), ("c", "d")], []),
        (HEADER, [("a", "b"), ("c", "d", "e")], ["inconsistent column counts"]),
        (HEADER, [("a", " ")], ["1 note(s) with an empty second field"]),
        (HEADER, [("a", "b"), ("a", "c")], ["1 duplicate first field(s)"]),
        ([], [("a", "b")], ["no header directives"]),
    ],
)
def test_finds_each_problem(
    header_lines: list[str], rows: list[tuple[str, ...]], expected: list[str]
) -> None:
    notes = [Note(index, row, ()) for index, row in enumerate(rows)]
    deck = Deck({}, header_lines, None, notes)
    stats = DeckStatsAggregator(deck).aggregate()
    problems = DeckValidator(deck, stats).find_problems()
    assert len(problems) == len(expected)
    assert all(map(str.startswith, problems, expected))
