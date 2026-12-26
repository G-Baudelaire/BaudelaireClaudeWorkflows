from collections import defaultdict
from collections.abc import Iterable
from statistics import mode

from ..decks.note import Note
from ..decks.note_index import NoteIndex
from .checks import (
    Check,
    Flag,
    ambiguous_side,
    cloze_without_number,
    conjunction_front,
    context_dependent,
    dangling_pronoun,
    duplicate_front,
    empty_back,
    empty_front,
    empty_table_cell,
    escaped_line_break,
    field_count,
    list_front,
    long_front,
    lost_indentation,
    malformed_html,
    markdown_markup,
    multi_question,
    no_example,
    stapled_front,
    thin_back,
    unbalanced_cloze,
    untagged,
    vague_back,
)
from .lint_result import FlaggedNote, LintResult

DEFAULT_CHECKS: tuple[Check, ...] = (
    empty_front,
    long_front,
    multi_question,
    stapled_front,
    conjunction_front,
    list_front,
    empty_back,
    vague_back,
    thin_back,
    no_example,
    context_dependent,
    dangling_pronoun,
    untagged,
    unbalanced_cloze,
    cloze_without_number,
    escaped_line_break,
    malformed_html,
    markdown_markup,
    lost_indentation,
    empty_table_cell,
)


def lint_deck(notes: list[Note]) -> LintResult:
    index, widths = NoteIndex(notes), _find_usual_widths(notes)
    deck_checks = (field_count(widths), duplicate_front(index), ambiguous_side(index))
    checks = [*DEFAULT_CHECKS, *deck_checks]
    results = [FlaggedNote(note, lint(note, checks)) for note in notes]
    return LintResult(len(notes), [result for result in results if result.flags])


def lint(note: Note, checks: Iterable[Check]) -> list[Flag]:
    return [flag for check in checks if (flag := check(note))]


def _find_usual_widths(notes: list[Note]) -> dict[str, int]:
    widths: defaultdict[str, list[int]] = defaultdict(list)
    for note in notes:
        widths[note.kind].append(len(note.fields))
    return {kind: mode(counts) for kind, counts in widths.items()}
