from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format


@final
@dataclass(frozen=True, kw_only=True)
class GrammarPoint(Format):
    """The pattern with its variants (`로 / 으로`) on the front, and its meaning then the
    rule for choosing a variant on the back. One short example sentence goes in Extra.

    Good for: particles, suffixes and conjugation patterns.
    """

    notetype = NoteType.BASIC

    pattern: str
    meaning: str
    rule: str
    example: str

    @override
    def fields(self) -> list[str]:
        return [self.pattern, f"{self.meaning} — {self.rule}", self.example]
