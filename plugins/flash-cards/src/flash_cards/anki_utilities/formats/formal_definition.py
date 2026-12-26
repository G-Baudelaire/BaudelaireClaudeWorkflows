from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format


@final
@dataclass(frozen=True, kw_only=True)
class FormalDefinition(Format):
    """The front asks what X is or when X is a Y, and the back states the definition in
    MathJax. Extra gives an example, a counterexample or the closest related idea.

    Good for: maths and quant definitions, formulas and theorems. For a formula, the
    front names it and the back is the displayed formula `\\[...\\]`.
    """

    notetype = NoteType.BASIC

    question: str
    definition: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [self.question, self.definition, self.extra]
