import pytest
from flash_cards.anki_utilities.decks.note import Note
from flash_cards.anki_utilities.linting.checks import (
    Check,
    dangling_pronoun,
    field_count,
    lost_indentation,
    malformed_html,
    no_example,
    thin_back,
)

LONG_BACK = "It walks a sorted tree of keys"


def find_detail(check: Check, front: str, back: str) -> str | None:
    flag = check(Note(0, (front, back), ()))
    return flag.detail if flag else None


@pytest.mark.parametrize(
    ("front", "back", "detail"),
    [
        ("What is a join?", "Two tables", "2 words, conceptual question"),
        ("Why index?", "Speed", "1 words, conceptual question"),
        ("What is a join?", "", None),
        ("What is a join?", LONG_BACK, None),
        ("What is a join?", "<code>JOIN</code>", None),
        ("What is a join?", "[sound:a.mp3] join", None),
        ("What is a keyword?", "Reserved word", None),
        ("What is {{c1::a join}}?", "Two tables", None),
        ("Name a join", "Inner", None),
    ],
)
def test_thin_back(front: str, back: str, detail: str | None) -> None:
    assert find_detail(thin_back, front, back) == detail


@pytest.mark.parametrize(
    ("front", "back", "flagged"),
    [
        ("How does an index work", LONG_BACK, True),
        ("Explain indexes", "Sorted keys", False),
        ("Explain indexes", f"{LONG_BACK}, e.g. a B-tree", False),
        ("Explain {{c1::indexes}}", LONG_BACK, False),
        ("What is an index?", LONG_BACK, False),
    ],
)
def test_no_example(front: str, back: str, flagged: bool) -> None:
    assert bool(find_detail(no_example, front, back)) == flagged


@pytest.mark.parametrize(
    ("front", "back", "flagged"),
    [
        ("This is sorted", "yes", True),
        ('This prints?<div class="code">1</div>', "yes", False),
        ("This is {{c1::sorted}}", "yes", False),
        ("This is sorted", "[sound:a.mp3]", False),
        ("Is this sorted", "yes", False),
    ],
)
def test_dangling_pronoun(front: str, back: str, flagged: bool) -> None:
    assert bool(find_detail(dangling_pronoun, front, back)) == flagged


def test_malformed_html_names_the_first_unknown_tag() -> None:
    detail = find_detail(malformed_html, "<b>ok</b>", "<Foo> <bar>")
    assert detail == "unknown tag `<Foo>`: escape `<` as `&lt;`"


def test_lost_indentation_checks_every_block() -> None:
    back = '<div class="code">a</div><div class="code">b<br>  c</div>'
    detail = find_detail(lost_indentation, "front", back)
    assert detail == "indent will collapse before 'c'"


def test_field_count_ignores_kinds_without_a_usual_width() -> None:
    assert find_detail(field_count({}), "front", "back") is None
    detail = find_detail(field_count({"non-cloze": 3}), "front", "back")
    assert detail == "2 fields, the deck's non-cloze notes use 3"
