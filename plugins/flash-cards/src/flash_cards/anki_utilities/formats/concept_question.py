from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format


@final
@dataclass(frozen=True, kw_only=True)
class ConceptQuestion(Format):
    """One what, why, when or which question, answered in one or two sentences. Extra
    holds the consequence, the exception or the related fact, never part of the answer.

    Good for: mechanisms, invariants, design reasons, pitfalls, and definitions of
    non-mathematical terms.
    """

    notetype = NoteType.BASIC

    question: str
    answer: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [self.question, self.answer, self.extra]
