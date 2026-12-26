import pytest
from flash_cards.anki_utilities.formats.markup import code_block, escape


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a\nb", "a<br>b"),
        ("\na\n", "a"),
        ("if x:\n    y", "if x:<br>&nbsp; &nbsp; y"),
        ("a   b c", "a&nbsp; &nbsp;b c"),
        (" a", "&nbsp;a"),
        ("a < b", "a &lt; b"),
    ],
)
def test_code_block_keeps_layout(text: str, expected: str) -> None:
    assert code_block(text) == f'<div class="code">{expected}</div>'


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a < b > c & d", "a &lt; b &gt; c &amp; d"),
        ("&lt;&gt;&amp;&nbsp;", "&lt;&gt;&amp;&nbsp;"),
    ],
)
def test_escape_leaves_existing_entities_alone(text: str, expected: str) -> None:
    assert escape(text) == expected
