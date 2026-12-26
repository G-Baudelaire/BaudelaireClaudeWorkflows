from ..decks.note import Note
from .checks import Code
from .lint_result import LintResult

FRONT_LENGTH = 80
DISCLAIMER = (
    "Flags indicate shape, not correctness. Read each flagged card before changing it."
)

Occurrences = list[tuple[Note, str]]


def render_report(result: LintResult, max_examples: int) -> str:
    groups = result.group_by_code().items()
    ranked = sorted(groups, key=lambda group: len(group[1]), reverse=True)
    lines = [*_render_header(result, len(ranked)), *_render_table(ranked)]
    for code, occurrences in ranked:
        lines += _render_section(code, occurrences, max_examples)
    return "\n".join(lines)


def _render_header(result: LintResult, issue_types: int) -> list[str]:
    percentage = result.clean * 100 // max(result.total, 1)
    return [
        "# Flashcard lint report\n",
        f"- notes: **{result.total}**",
        f"- notes with no mechanical flags: **{result.clean}** ({percentage}%)",
        f"- distinct issue types: **{issue_types}**\n",
        f"{DISCLAIMER}\n",
    ]


def _render_table(ranked: list[tuple[Code, Occurrences]]) -> list[str]:
    header = ["## Issues by type\n", "| Rule | Issue | Cards |", "|---|---|---|"]
    rows = [f"| {code.rule} | `{code}` | {len(items)} |" for code, items in ranked]
    return [*header, *rows, ""]


def _render_section(
    code: Code, occurrences: Occurrences, max_examples: int
) -> list[str]:
    title = f"### `{code}` (rule {code.rule}) — {len(occurrences)} card(s)\n"
    examples = [
        f"- **#{note.index}** {note.front[:FRONT_LENGTH]} — _{detail}_"
        for note, detail in occurrences[:max_examples]
    ]
    hidden = len(occurrences) - max_examples
    more = [f"- …and {hidden} more"] if hidden > 0 else []
    return [title, *examples, *more, ""]
