from flash_cards.anki_utilities.decks.deck import Deck
from flash_cards.anki_utilities.decks.deck_stats import DeckStatsAggregator
from flash_cards.anki_utilities.decks.note import Note

NOTES = [
    Note(0, ("a", "b"), ("t",)),
    Note(1, (" a ", " "), ("t", "u")),
    Note(2, ("c",), ()),
]
DECK = Deck({"html": "true"}, ["#html:true"], 3, NOTES)


def test_aggregates_every_stat() -> None:
    assert DeckStatsAggregator(DECK).aggregate() == {
        "notes": 3,
        "header": {"html": "true"},
        "column_counts": {3: 2, 2: 1},
        "tagged_notes": 2,
        "untagged_notes": 1,
        "distinct_tags": {"t": 2, "u": 1},
        "duplicate_fronts": ["a"],
        "empty_backs": 2,
    }


def test_allows_an_empty_second_field_on_cloze_notes() -> None:
    notes = [Note(0, ("{{c1::a}} b", ""), ()), Note(1, ("{{c1::a}} c",), ())]
    deck = Deck({}, ["#html:true"], None, notes)
    assert DeckStatsAggregator(deck).aggregate()["empty_backs"] == 0
