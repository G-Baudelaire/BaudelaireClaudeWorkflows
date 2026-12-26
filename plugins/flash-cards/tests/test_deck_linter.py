import pytest
from flash_cards.anki_utilities.decks.note import Note
from flash_cards.anki_utilities.linting.checks import Code
from flash_cards.anki_utilities.linting.deck_linter import lint_deck
from flash_cards.anki_utilities.linting.lint_report import render_report
from flash_cards.anki_utilities.linting.lint_summary import build_summary


def make_notes(*fronts: str) -> list[Note]:
    return [
        Note(index, (front, "a clear answer"), ("topic",))
        for index, front in enumerate(fronts)
    ]


def find_duplicates(*fronts: str) -> dict[int, str]:
    groups = lint_deck(make_notes(*fronts)).group_by_code()
    found = groups.get(Code.DUPLICATE_FRONT, [])
    return {note.index: detail for note, detail in found}


def test_flags_every_note_sharing_a_front() -> None:
    assert find_duplicates("Join", "Index", "join?", "JOIN.") == {
        0: "also at note(s) [2, 3]",
        2: "also at note(s) [0, 3]",
        3: "also at note(s) [0, 2]",
    }


@pytest.mark.parametrize(
    "fronts", [("What does % match?", "What does _ match?"), ("", "")]
)
def test_ignores_fronts_that_are_not_duplicates(fronts: tuple[str, str]) -> None:
    assert find_duplicates(*fronts) == {}


def test_field_counts_are_compared_within_a_note_type() -> None:
    notes = [
        Note(0, ("a", "b", "c"), ("t",), notetype="Wide"),
        Note(1, ("d", "e", "f"), ("t",), notetype="Wide"),
        Note(2, ("g", "h"), ("t",), notetype="Narrow"),
    ]
    assert lint_deck(notes).group_by_code().get(Code.FIELD_COUNT) is None


def test_counts_duplicates_as_flagged_notes() -> None:
    result = lint_deck(make_notes("Join", "Index", "Join"))
    summary = build_summary(result)
    assert result.clean == 1
    assert summary["flagged_notes"] == 2
    assert [note["index"] for note in summary["notes"]] == [0, 2]


def test_report_limits_the_examples_shown() -> None:
    report = render_report(lint_deck(make_notes("Join", "Join", "Join")), 1)
    assert "- **#0** Join — _also at note(s) [1, 2]_\n- …and 2 more" in report
