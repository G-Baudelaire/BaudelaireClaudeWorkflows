from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import snippet


@final
@dataclass(frozen=True, kw_only=True)
class TaskToCode(Format):
    """An imperative task in plain English on the front, and only the code that does it
    on the back. Extra holds a gotcha or an alternative.

    Good for: shell commands, SQL, library calls, anything the learner has to produce
    rather than recognise. If the task needs a schema, give it in brackets on the front.
    """

    notetype = NoteType.BASIC

    task: str
    code: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [self.task, snippet(self.code), self.extra]
