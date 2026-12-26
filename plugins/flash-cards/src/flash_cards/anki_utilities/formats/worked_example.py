from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import code_block


@final
@dataclass(frozen=True, kw_only=True)
class WorkedExample(Format):
    """A concept question whose Extra shows the input, the call and the output as code
    blocks under an Example label. The back still answers on its own.

    Good for: data transformations (melt, pivot, groupby), where the table before and
    after is what makes it click. Reuse one small input across the cards of a topic.
    """

    notetype = NoteType.BASIC

    question: str
    answer: str
    example_input: str
    example_call: str
    example_output: str
    gotcha: str = ""

    @override
    def fields(self) -> list[str]:
        blocks = (self.example_input, self.example_call, self.example_output)
        extra = "<b>Example</b><br>" + "<br>".join(map(code_block, blocks))
        if self.gotcha:
            extra += f"<br>Gotcha: {self.gotcha}"
        return [self.question, self.answer, extra]
