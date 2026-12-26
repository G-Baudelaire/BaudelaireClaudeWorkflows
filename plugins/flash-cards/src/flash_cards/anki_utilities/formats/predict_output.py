from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import code_block, escape


@final
@dataclass(frozen=True, kw_only=True)
class PredictOutput(Format):
    """The front asks for the output of a small code block, and the back is only the
    output. Extra explains the step people get wrong.

    Good for: pointer and reference semantics, evaluation order, and traversal orders
    (an ASCII tree goes in the code).
    """

    notetype = NoteType.BASIC

    code: str
    output: str
    explanation: str = ""

    @override
    def fields(self) -> list[str]:
        output = code_block(self.output) if "\n" in self.output else escape(self.output)
        return [
            f"<p>What is the output?</p>{code_block(self.code)}",
            output,
            self.explanation,
        ]
