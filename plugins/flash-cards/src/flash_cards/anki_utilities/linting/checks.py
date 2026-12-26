import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from ..decks.note import Note
from ..decks.note_index import NoteIndex

FRONT_CHAR_LIMIT = 120
FRONT_WORD_LIMIT = 22
THIN_BACK_WORDS = 4
CODE_BLOCK = re.compile(r'<div class="code">(.*?)</div>', flags=re.DOTALL)
PLAIN_INDENT = re.compile(r"(?:^|<br\s*/?>)[ \t]+(\S.{0,30})")
TAG_NAME = re.compile(r"</?([A-Za-z][^\s>/]*)")
CODE_OR_MATH = re.compile(r"<code>|<div class=\"code\">|\\\(|\\\[")
ANCHOR = re.compile(r'<div class="code">|<table|<img')
LEADING_PRONOUN = re.compile(r"^(?:this|these|that|those|it)\b", re.IGNORECASE)
EXPLANATORY_FRONT = re.compile(
    r"^(?:explain|describe)\b|^how does .+ work\b", re.IGNORECASE
)
CONCEPTUAL_FRONT = re.compile(
    r"^(?:why|explain|describe)\b|^what (?:is|are) (?:an? |the )?\S+(?: \S+){0,2}\?$",
    re.IGNORECASE,
)
LOOKUP_FRONT = re.compile(
    r"\b(?:stand for|stands for|mean|called|keyword|syntax|which (?:clause|keyword|constraint|operator|function))\b",
    re.IGNORECASE,
)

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
    rule: str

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
    AMBIGUOUS_SIDE = "ambiguous_side", "3"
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
    if not note.front:
        return Flag(Code.EMPTY_FRONT, "note has no first field")
    return None


def long_front(note: Note) -> Flag | None:
    words = note.front_prose.split()
    if not note.is_cloze and (
        len(note.front_prose) > FRONT_CHAR_LIMIT or len(words) > FRONT_WORD_LIMIT
    ):
        return Flag(
            Code.LONG_FRONT, f"{len(note.front_prose)} chars / {len(words)} words"
        )
    return None


def multi_question(note: Note) -> Flag | None:
    if note.front.count("?") > 1:
        return Flag(
            Code.MULTI_QUESTION,
            f"{note.front.count('?')} question marks on the front",
        )
    return None


def stapled_front(note: Note) -> Flag | None:
    if re.search(r"\bextra\s*\d", note.front, flags=re.IGNORECASE) or re.search(
        r"\bpart\s*\d\s*:", note.front, flags=re.IGNORECASE
    ):
        return Flag(Code.STAPLED_FRONT, "front bundles numbered sub-questions")
    return None


def conjunction_front(note: Note) -> Flag | None:
    if not note.is_cloze and _contains_any_patterns(
        SECOND_QUESTION_PATTERNS, note.front_prose
    ):
        return Flag(Code.CONJUNCTION_FRONT, "'and' starts a second question or task")
    return None


def list_front(note: Note) -> Flag | None:
    if re.search(
        r"\bname\s+(\d+|two|three|four|five|six)\b", note.front, flags=re.IGNORECASE
    ):
        return Flag(
            Code.LIST_FRONT, "asks for a list — consider cloze or one card per item"
        )
    return None


def empty_back(note: Note) -> Flag | None:
    if not note.is_cloze and not note.back:
        return Flag(Code.EMPTY_BACK, "no answer content in any field after the first")
    return None


def vague_back(note: Note) -> Flag | None:
    if note.back and _contains_any_patterns(VAGUE_BACK_PATTERNS, note.back):
        return Flag(Code.VAGUE_BACK, f"back reads as a placeholder: {note.back[:60]!r}")
    return None


def thin_back(note: Note) -> Flag | None:
    word_count = len(note.back.split())
    exempt = note.is_cloze or note.has_audio or CODE_OR_MATH.search(note.back_raw)
    if exempt or not 0 < word_count <= THIN_BACK_WORDS:
        return None
    if CONCEPTUAL_FRONT.search(note.front) and not LOOKUP_FRONT.search(note.front):
        return Flag(Code.THIN_BACK, f"{word_count} words, conceptual question")
    return None


def no_example(note: Note) -> Flag | None:
    explains = not note.is_cloze and EXPLANATORY_FRONT.search(note.front)
    if not explains or len(note.back.split()) <= THIN_BACK_WORDS:
        return None
    if _contains_any_patterns(EXAMPLE_MARKERS, note.back_raw):
        return None
    return Flag(Code.NO_EXAMPLE, "explanatory card with no example on the back")


def context_dependent(note: Note) -> Flag | None:
    if _contains_any_patterns(CONTEXT_PATTERNS, note.front) or _contains_any_patterns(
        CONTEXT_PATTERNS, note.back
    ):
        return Flag(Code.CONTEXT_DEPENDENT, "refers to material outside the card")
    return None


def dangling_pronoun(note: Note) -> Flag | None:
    exempt = note.is_cloze or note.has_audio or ANCHOR.search(note.front_raw)
    if not exempt and LEADING_PRONOUN.search(note.front):
        return Flag(Code.DANGLING_PRONOUN, "front opens with an unanchored pronoun")
    return None


def untagged(note: Note) -> Flag | None:
    if not note.tags or set(note.tags) <= {"leech", "marked"}:
        return Flag(Code.UNTAGGED, "no topical tag")
    return None


def unbalanced_cloze(note: Note) -> Flag | None:
    blob = note.front_raw + note.back_raw
    if _contains_cloze(note) and blob.count("{{") != blob.count("}}"):
        return Flag(Code.BROKEN_CLOZE, "unbalanced cloze braces")
    return None


def cloze_without_number(note: Note) -> Flag | None:
    blob = note.front_raw + note.back_raw
    if _contains_cloze(note) and not re.search(r"\{\{c\d+::", blob):
        return Flag(Code.BROKEN_CLOZE, "cloze braces without a c-number")
    return None


def escaped_line_break(note: Note) -> Flag | None:
    if any(
        re.search(r"&lt;br\s*/?&gt;", field, flags=re.IGNORECASE)
        for field in note.fields
    ):
        return Flag(Code.ESCAPED_LINE_BREAK, "`&lt;br&gt;` renders as literal text")
    return None


def malformed_html(note: Note) -> Flag | None:
    tags = (tag for field in note.fields for tag in TAG_NAME.finditer(field))
    for tag in tags:
        if tag.group(1).lower() not in KNOWN_TAGS:
            detail = f"unknown tag `<{tag.group(1)}>`: escape `<` as `&lt;`"
            return Flag(Code.MALFORMED_HTML, detail)
    return None


def markdown_markup(note: Note) -> Flag | None:
    for text in (note.front_prose, note.back_prose):
        if match := re.search(
            r"\*\*\S[^*]*\*\*|(?<![\w*])\*\S[^*]*?(?<=\S)\*(?![\w*])|`[^`]+`",
            text,
        ):
            return Flag(Code.MARKDOWN_MARKUP, f"{match.group()[:40]!r} shows as typed")
    return None


def lost_indentation(note: Note) -> Flag | None:
    blocks = (block for field in note.fields for block in CODE_BLOCK.finditer(field))
    for block in blocks:
        if match := PLAIN_INDENT.search(block.group(1)):
            detail = f"indent will collapse before {match.group(1)!r}"
            return Flag(Code.LOST_INDENTATION, detail)
    return None


def empty_table_cell(note: Note) -> Flag | None:
    if any(
        re.search(r"<td[^>]*>(?:\s|&nbsp;|<[^>]+>)*</td>", field)
        for field in note.fields
    ):
        return Flag(Code.EMPTY_TABLE_CELL, "a table cell has no text")
    return None


def _contains_cloze(note: Note) -> bool:
    return "{{c" in note.front_raw or "{{c" in note.back_raw


def field_count(expected: dict[str, int]) -> Check:
    def check(note: Note) -> Flag | None:
        width, usual = len(note.fields), expected.get(note.kind, 0)
        if usual and width != usual:
            detail = f"{width} fields, the deck's {note.kind} notes use {usual}"
            return Flag(Code.FIELD_COUNT, detail)
        return None

    return check


def duplicate_front(index: NoteIndex) -> Check:
    def check(note: Note) -> Flag | None:
        matches = index.find_matches(note)
        others = [match.note.index for match in matches if match.is_duplicate]
        if others:
            return Flag(Code.DUPLICATE_FRONT, f"also at note(s) {others}")
        return None

    return check


def ambiguous_side(index: NoteIndex) -> Check:
    def check(note: Note) -> Flag | None:
        matches = index.find_matches(note)
        clashes = [match for match in matches if not match.is_duplicate]
        found = [f"{' and '.join(m.sides)} of note {m.note.index}" for m in clashes]
        if found:
            return Flag(Code.AMBIGUOUS_SIDE, f"same {', '.join(found)}: add a [hint]")
        return None

    return check


def _contains_any_patterns(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)
