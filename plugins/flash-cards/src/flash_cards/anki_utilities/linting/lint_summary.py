from typing import TypedDict

from .checks import Code
from .lint_result import FlaggedNote, LintResult

FRONT_LENGTH = 100


class FlagSummary(TypedDict):
    rule: str
    code: Code
    detail: str


class NoteSummary(TypedDict):
    index: int
    front: str
    flags: list[FlagSummary]


class LintSummary(TypedDict):
    total_notes: int
    flagged_notes: int
    counts: dict[str, int]
    notes: list[NoteSummary]


def build_summary(result: LintResult) -> LintSummary:
    groups = result.group_by_code().items()
    return {
        "total_notes": result.total,
        "flagged_notes": len(result.flagged),
        "counts": {f"{code} (rule {code.rule})": len(items) for code, items in groups},
        "notes": [_summarise_note(item) for item in result.flagged],
    }


def _summarise_note(item: FlaggedNote) -> NoteSummary:
    return {
        "index": item.note.index,
        "front": item.note.front[:FRONT_LENGTH],
        "flags": [
            {"rule": flag.rule, "code": flag.code, "detail": flag.detail}
            for flag in item.flags
        ],
    }
