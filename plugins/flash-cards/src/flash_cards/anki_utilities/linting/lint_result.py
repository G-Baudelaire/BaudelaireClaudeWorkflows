from collections import defaultdict
from dataclasses import dataclass
from typing import final

from ..decks.note import Note
from .checks import Code, Flag


@dataclass(frozen=True)
class FlaggedNote:
    note: Note
    flags: list[Flag]


@final
@dataclass(frozen=True)
class LintResult:
    total: int
    flagged: list[FlaggedNote]

    @property
    def clean(self) -> int:
        return self.total - len(self.flagged)

    def group_by_code(self) -> dict[Code, list[tuple[Note, str]]]:
        groups: defaultdict[Code, list[tuple[Note, str]]] = defaultdict(list)
        for item in self.flagged:
            for flag in item.flags:
                groups[flag.code].append((item.note, flag.detail))
        return dict(groups)
