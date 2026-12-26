import json
import sys
from pathlib import Path

import pytest
from flash_cards.anki_utilities.commands.compare_notes import main
from flash_cards.anki_utilities.decks.note import Note
from flash_cards.anki_utilities.decks.note_comparer import compare_notes
from flash_cards.anki_utilities.linting.checks import Code
from flash_cards.anki_utilities.linting.deck_linter import lint_deck

KOREAN = "Korean vocab (skill)"
STOCK_REVERSED = "Basic (and reversed card)"


def make_note(front: str, back: str, notetype: str = "korean_vocab") -> Note:
    return Note(0, (front, back), ("t",), notetype=notetype)


def classify(note: Note, other: Note) -> str:
    report = compare_notes([note], [other])
    names = ("new", "duplicates", "clashes")
    return next(name for name in names if report[name])


@pytest.mark.parametrize(
    ("front", "back", "expected"),
    [
        ("Snow", "비", "new"),
        ("eye!", "<b>눈</b> ", "duplicates"),
        ("Snow", "눈", "clashes"),
        ("Eye", "안구", "clashes"),
        ("Snow", "눈 [weather]", "new"),
    ],
)
def test_two_way_cards_need_both_sides_unique(
    front: str, back: str, expected: str
) -> None:
    existing = make_note("Eye", "눈", KOREAN)
    assert classify(make_note(front, back), existing) == expected


@pytest.mark.parametrize("notetype", ["basic", "Basic", "cloze"])
def test_one_way_cards_may_share_a_back(notetype: str) -> None:
    existing = make_note("Cost of a heap push?", "O(log n)", notetype)
    note = make_note("Cost of a binary search?", "O(log n)", notetype)
    assert classify(note, existing) == "new"


def test_clozes_with_empty_backs_do_not_clash() -> None:
    first, second = make_note("{{c1::a}}", "", "cloze"), make_note("{{c1::b}}", "")
    assert classify(first, second) == "new"


@pytest.mark.parametrize("notetype", ["basic_reversed", STOCK_REVERSED])
def test_reversed_cards_may_not_share_a_back(notetype: str) -> None:
    existing = make_note("Dog", "Animal", notetype)
    assert classify(make_note("Cat", "Animal", notetype), existing) == "clashes"


def test_notes_waiting_to_leave_a_converted_type_still_count() -> None:
    existing = make_note("Eye", "눈", f"{KOREAN} - from {STOCK_REVERSED}")
    assert classify(make_note("Snow", "눈"), existing) == "clashes"


def test_compares_within_the_new_notes() -> None:
    notes = [make_note("Eye", "눈"), make_note("Snow", "눈")]
    report = compare_notes(notes, [])
    assert (len(report["new"]), len(report["clashes"])) == (1, 1)


def test_skips_and_counts_other_types_for_korean() -> None:
    existing = [make_note("눈", "Eye", STOCK_REVERSED), make_note("Eye", "x", "Basic")]
    report = compare_notes([make_note("Eye", "눈")], existing)
    assert (len(report["new"]), report["skipped"]) == (1, 2)


def test_a_note_does_not_match_its_own_older_version() -> None:
    old, new = Note(0, ("a", "b"), (), "g"), Note(0, ("a", "c"), (), "g")
    assert classify(new, old) == "new"


def test_lint_asks_for_hints_on_both_clashing_cards() -> None:
    notes = [Note(i, (en, "눈"), ("t",), notetype=KOREAN) for i, en in enumerate("ab")]
    found = lint_deck(notes).group_by_code()[Code.AMBIGUOUS_SIDE]
    assert [detail for _, detail in found] == [
        "same back of note 1: add a [hint]",
        "same back of note 0: add a [hint]",
    ]


def test_command_prints_the_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "new.json"
    _ = path.write_text('{"notes": [{"fields": ["눈", "eye"], "tags": []}]}')
    monkeypatch.setattr(sys, "argv", ["compare-notes", str(path), "--deck", str(path)])
    main()
    label = {"index": 0, "guid": None, "front": "눈", "back": "eye"}
    assert json.loads(capsys.readouterr().out)["duplicates"] == [
        {"note": label, "matches": [{**label, "sides": ["front"]}]}
    ]
