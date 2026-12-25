import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from .protocols import Note

FRONT_CHAR_LIMIT = 120  # ~2 rendered lines
FRONT_WORD_LIMIT = 22
THIN_BACK_WORDS = 4
CODE_BLOCK = re.compile(r'<div class="code">(.*?)</div>', flags=re.DOTALL)
PLAIN_INDENT = re.compile(r"(?:^|<br\s*/?>)[ \t]+(\S.{0,30})")

CONTEXT_PATTERNS = [
    r"\bfigure\s*\d",
    r"\bfig\.?\s*\d",
    r"\bdiagram above\b",
    r"\bimage above\b",
    r"\btable\s*\d+\.\d",
    r"\bslide\s*\d",
    r"\blecture\s*\d",
    r"\bchapter\s*\d",
    r"\bpage\s*\d+\b",
    r"\bas (?:seen|shown|discussed) (?:above|below|earlier|in class)\b",
    r"\bsee (?:above|below)\b",
    r"\bthe above\b",
    r"\bthe (?:previous|next|following|last) (?:card|question|answer|example|figure|diagram|table|slide|section|page|exercise)s?\b",
    r"\bmy notes\b",
    r"\bthis (?:course|module|unit)\b",
]

VAGUE_BACK_PATTERNS = [
    r"^\s*(?:it'?s )?complicated\.?\s*$",
    r"^\s*(?:it )?depends\.?\s*$",
    r"^\s*see (?:notes|slides|book|above)",
    r"^\s*tbd\.?\s*$",
    r"^\s*\?+\s*$",
    r"^\s*todo\b",
    r"^\s*n/?a\.?\s*$",
    r"^\s*\.\.\.\s*$",
]

EXAMPLE_MARKERS = [
    r"<div class=\"code\">",
    r"<pre",
    r"<code",
    r"\bexample\b",
    r"\be\.g\.",
    r"\bfor instance\b",
]

SECOND_QUESTION_PATTERNS = [
    r"\band\s+(?:(?:in|on|for|at|from)\s+)?(?:what|why|when|where|which|how|who)\b(?! else\b)",
    r"\band then\b",
    r"^(\w+)\b.*\band \1\b",
]

KNOWN_TAGS = frozenset(
    [
        "a",
        "anki-mathjax",
        "audio",
        "b",
        "big",
        "blockquote",
        "br",
        "center",
        "code",
        "div",
        "em",
        "font",
        "h1",
        "h2",
        "h3",
        "h4",
        "hr",
        "i",
        "img",
        "kbd",
        "li",
        "ol",
        "p",
        "pre",
        "s",
        "small",
        "span",
        "strong",
        "sub",
        "sup",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "u",
        "ul",
    ]
)


class Code(StrEnum):
    """An issue a check can raise, bound to the one rule it breaks."""

    rule: str  # "1".."8", or "-" for field hygiene

    def __new__(cls, value: str, rule: str) -> Self:
        member = str.__new__(cls, value)
        member._value_ = value
        member.rule = rule
        return member

    MULTI_QUESTION = "multi_question", "1"
    STAPLED_FRONT = "stapled_front", "1"
    CONJUNCTION_FRONT = "conjunction_front", "1"
    LIST_FRONT = "list_front", "1"
    DUPLICATE_FRONT = "duplicate_front", "1"
    BROKEN_CLOZE = "broken_cloze", "2"
    CONTEXT_DEPENDENT = "context_dependent", "3"
    DANGLING_PRONOUN = "dangling_pronoun", "3"
    THIN_BACK = "thin_back", "4"
    EMPTY_FRONT = "empty_front", "5"
    EMPTY_BACK = "empty_back", "5"
    VAGUE_BACK = "vague_back", "5"
    LONG_FRONT = "long_front", "6"
    NO_EXAMPLE = "no_example", "7"
    UNTAGGED = "untagged", "8"
    FIELD_COUNT = "field_count", "-"
    ESCAPED_LINE_BREAK = "escaped_line_break", "-"
    MALFORMED_HTML = "malformed_html", "-"
    MARKDOWN_MARKUP = "markdown_markup", "-"
    LOST_INDENTATION = "lost_indentation", "-"
    EMPTY_TABLE_CELL = "empty_table_cell", "-"


@dataclass(frozen=True)
class Flag:
    code: Code
    detail: str

    @property
    def rule(self) -> str:
        return self.code.rule


Check = Callable[[Note], Flag | None]


def empty_front(note: Note) -> Flag | None:
    """Rule 5: the front must exist."""
    if not note.front:
        return Flag(Code.EMPTY_FRONT, "note has no first field")
    return None


def long_front(note: Note) -> Flag | None:
    """Rule 6: the question on the front must be short."""
    words = note.front_prose.split()
    if not note.is_cloze and (
        len(note.front_prose) > FRONT_CHAR_LIMIT or len(words) > FRONT_WORD_LIMIT
    ):
        return Flag(
            Code.LONG_FRONT, f"{len(note.front_prose)} chars / {len(words)} words"
        )
    return None


def multi_question(note: Note) -> Flag | None:
    """Rule 1: one question per front."""
    if note.front.count("?") > 1:
        return Flag(
            Code.MULTI_QUESTION,
            f"{note.front.count('?')} question marks on the front",
        )
    return None


def stapled_front(note: Note) -> Flag | None:
    """Rule 1: no numbered sub-questions on one front."""
    if re.search(r"\bextra\s*\d", note.front, flags=re.IGNORECASE) or re.search(
        r"\bpart\s*\d\s*:", note.front, flags=re.IGNORECASE
    ):
        return Flag(Code.STAPLED_FRONT, "front bundles numbered sub-questions")
    return None


def conjunction_front(note: Note) -> Flag | None:
    """Rule 1: 'and' must not start a second question or task."""
    if not note.is_cloze and _contains_any_patterns(
        SECOND_QUESTION_PATTERNS, note.front_prose
    ):
        return Flag(Code.CONJUNCTION_FRONT, "'and' starts a second question or task")
    return None


def list_front(note: Note) -> Flag | None:
    """Rule 1: list questions belong in a cloze or one card per item."""
    if re.search(
        r"\bname\s+(\d+|two|three|four|five|six)\b", note.front, flags=re.IGNORECASE
    ):
        return Flag(
            Code.LIST_FRONT, "asks for a list — consider cloze or one card per item"
        )
    return None


def empty_back(note: Note) -> Flag | None:
    """Rule 5: the back must exist."""
    if not note.is_cloze and not note.back:
        return Flag(Code.EMPTY_BACK, "no answer content in any field after the first")
    return None


def vague_back(note: Note) -> Flag | None:
    """Rule 5: the back must say something, not a placeholder."""
    if note.back and _contains_any_patterns(VAGUE_BACK_PATTERNS, note.back):
        return Flag(Code.VAGUE_BACK, f"back reads as a placeholder: {note.back[:60]!r}")
    return None


def thin_back(note: Note) -> Flag | None:
    """Rule 4: a concept needs more than a bare phrase."""
    if (
        note.is_cloze
        or note.has_audio
        or not note.back
        or re.search(r"<code>|<div class=\"code\">|\\\(|\\\[", note.back_raw)
        or len(note.back.split()) > THIN_BACK_WORDS
    ):
        return None
    conceptual = re.search(
        r"^(?:why|explain|describe)\b|^what (?:is|are) (?:an? |the )?\S+(?: \S+){0,2}\?$",
        note.front,
        flags=re.IGNORECASE,
    )
    lookup = re.search(
        r"\b(?:stand for|stands for|mean|called|keyword|syntax|which (?:clause|keyword|constraint|operator|function))\b",
        note.front,
        flags=re.IGNORECASE,
    )
    if conceptual and not lookup:
        return Flag(
            Code.THIN_BACK, f"{len(note.back.split())} words, conceptual question"
        )
    return None


def no_example(note: Note) -> Flag | None:
    """Rule 7: an explanation of how something works needs an example."""
    if (
        not note.is_cloze
        and note.back
        and not _contains_any_patterns(EXAMPLE_MARKERS, note.back_raw)
        and re.search(
            r"^(?:explain|describe)\b|^how does .+ work\b",
            note.front,
            flags=re.IGNORECASE,
        )
        and len(note.back.split()) > THIN_BACK_WORDS
    ):
        return Flag(Code.NO_EXAMPLE, "explanatory card with no example on the back")
    return None


def context_dependent(note: Note) -> Flag | None:
    """Rule 3: the card must not rely on outside material."""
    if _contains_any_patterns(CONTEXT_PATTERNS, note.front) or _contains_any_patterns(
        CONTEXT_PATTERNS, note.back
    ):
        return Flag(Code.CONTEXT_DEPENDENT, "refers to material outside the card")
    return None


def dangling_pronoun(note: Note) -> Flag | None:
    """Rule 3: the front must not open with a pronoun whose referent is off the card."""
    anchored = re.search(r'<div class="code">|<table|<img', note.front_raw)
    if (
        not note.is_cloze
        and not note.has_audio
        and not anchored
        and re.match(
            r"^(?:this|these|that|those|it)\b", note.front, flags=re.IGNORECASE
        )
    ):
        return Flag(Code.DANGLING_PRONOUN, "front opens with an unanchored pronoun")
    return None


def untagged(note: Note) -> Flag | None:
    """Rule 8: every note needs a topical tag."""
    if not note.tags or set(note.tags) <= {"leech", "marked"}:
        return Flag(Code.UNTAGGED, "no topical tag")
    return None


def unbalanced_cloze(note: Note) -> Flag | None:
    """Rule 2: cloze braces must balance."""
    blob = note.front_raw + note.back_raw
    if _contains_cloze(note) and blob.count("{{") != blob.count("}}"):
        return Flag(Code.BROKEN_CLOZE, "unbalanced cloze braces")
    return None


def cloze_without_number(note: Note) -> Flag | None:
    """Rule 2: cloze braces need a c-number."""
    blob = note.front_raw + note.back_raw
    if _contains_cloze(note) and not re.search(r"\{\{c\d+::", blob):
        return Flag(Code.BROKEN_CLOZE, "cloze braces without a c-number")
    return None


def escaped_line_break(note: Note) -> Flag | None:
    """Field hygiene: an escaped <br> shows on the card as literal text."""
    if any(
        re.search(r"&lt;br\s*/?&gt;", field, flags=re.IGNORECASE)
        for field in note.fields
    ):
        return Flag(Code.ESCAPED_LINE_BREAK, "`&lt;br&gt;` renders as literal text")
    return None


def malformed_html(note: Note) -> Flag | None:
    """Field hygiene: an unknown tag means a raw < swallowed the text after it."""
    for field in note.fields:
        for tag in re.finditer(r"</?([A-Za-z][^\s>/]*)", field):
            name = tag.group(1)
            if name.lower() not in KNOWN_TAGS:
                return Flag(
                    Code.MALFORMED_HTML, f"unknown tag `<{name}>`: escape `<` as `&lt;`"
                )
    return None


def markdown_markup(note: Note) -> Flag | None:
    """Field hygiene: Markdown does not render in Anki."""
    for text in (note.front_prose, note.back_prose):
        if match := re.search(
            r"\*\*\S[^*]*\*\*|(?<![\w*])\*\S[^*]*?(?<=\S)\*(?![\w*])|`[^`]+`",
            text,
        ):
            return Flag(Code.MARKDOWN_MARKUP, f"{match.group()[:40]!r} shows as typed")
    return None


def lost_indentation(note: Note) -> Flag | None:
    """Field hygiene: indentation in a code block needs &nbsp;."""
    for field in note.fields:
        for block in CODE_BLOCK.finditer(field):
            if match := PLAIN_INDENT.search(block.group(1)):
                return Flag(
                    Code.LOST_INDENTATION,
                    f"indent will collapse before {match.group(1)!r}",
                )
    return None


def empty_table_cell(note: Note) -> Flag | None:
    """Field hygiene: an empty cell in a table has lost its content."""
    if any(
        re.search(r"<td[^>]*>(?:\s|&nbsp;|<[^>]+>)*</td>", field)
        for field in note.fields
    ):
        return Flag(Code.EMPTY_TABLE_CELL, "a table cell has no text")
    return None


def _contains_cloze(note: Note) -> bool:
    """Rule 2 checks only apply when cloze markup is present."""
    return "{{c" in note.front_raw or "{{c" in note.back_raw


def field_count(expected: dict[bool, int]) -> Check:
    """Field hygiene: every note has its kind's usual field count. Built per deck."""

    def check(note: Note) -> Flag | None:
        usual = expected.get(note.is_cloze, 0)
        if usual and len(note.fields) != usual:
            kind = "cloze" if note.is_cloze else "non-cloze"
            return Flag(
                Code.FIELD_COUNT,
                f"{len(note.fields)} fields, the deck's {kind} notes use {usual}",
            )
        return None

    return check


def _contains_any_patterns(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)
