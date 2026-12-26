from dataclasses import replace

import pytest
from flash_cards.anki_utilities.anki_collection.collection_snapshot import (
    CardState,
    CollectionSnapshot,
    NoteState,
)
from flash_cards.anki_utilities.rehearsal.snapshot_comparer import SnapshotComparer

NOTE = NoteState(1, {10: "front", 11: "back"}, frozenset({"topic", "leech"}))
CARD = CardState(note_id=1, template=20, schedule=(30, 2))
BEFORE = CollectionSnapshot({1: NOTE}, {5: CARD}, frozenset({"Basic"}), 3)
SWAPPED = replace(NOTE, notetype_id=2, fields={11: "back", 10: "front", 12: ""})


def find_problems(after: CollectionSnapshot, *updated: int) -> list[str]:
    return SnapshotComparer(BEFORE, after, frozenset(updated)).find_problems()


@pytest.mark.parametrize(
    "note", [NOTE, SWAPPED, replace(NOTE, tags=frozenset({"topic"}))]
)
def test_accepts_updates_that_keep_content(note: NoteState) -> None:
    assert find_problems(replace(BEFORE, notes={1: note}), 1) == []


@pytest.mark.parametrize(
    ("note", "problem"),
    [
        (replace(NOTE, tags=frozenset()), "1 note(s) lost tags"),
        (replace(SWAPPED, fields={10: "front"}), "1 note(s) lost content"),
    ],
)
def test_reports_lost_note_data(note: NoteState, problem: str) -> None:
    assert find_problems(replace(BEFORE, notes={1: note}), 1) == [problem]


def test_reports_changes_outside_the_package() -> None:
    after = replace(BEFORE, notes={1: replace(NOTE, fields={10: "x", 11: "back"})})
    assert find_problems(after) == ["1 note(s) outside the package changed"]


@pytest.mark.parametrize(
    ("cards", "problem"),
    [
        ({}, "1 existing card(s) removed"),
        ({5: CARD, 6: CARD}, "1 card(s) added to existing notes"),
        (
            {5: replace(CARD, schedule=(30, 9))},
            "1 card(s) with changed scheduling",
        ),
        ({5: replace(CARD, template=21)}, "1 card(s) on a different template"),
    ],
)
def test_reports_card_changes(cards: dict[int, CardState], problem: str) -> None:
    assert find_problems(replace(BEFORE, cards=cards)) == [problem]


def test_reports_removed_notes_forks_and_reviews() -> None:
    after = CollectionSnapshot({}, {5: CARD}, frozenset({"Basic", "Basic+"}), 2)
    assert find_problems(after) == [
        "1 note type(s) forked",
        "1 existing note(s) removed",
        "1 review log entries added or removed",
    ]
