import itertools
from dataclasses import dataclass
from typing import final, override

from ..build_apkg import code_block
from ..note_type import NoteType
from .format import Format
from .markup import blanks


@final
@dataclass(frozen=True, kw_only=True)
class CodeSkeleton(Format):
    """A label naming the algorithm, then its code with only the lines that carry the
    idea blanked. A step that spans several lines is one blank.

    Good for: algorithm templates, loop conditions, clause order and boilerplate. Leave
    the setup and return lines visible: they are the cue.
    """

    notetype = NoteType.CLOZE

    label: str
    code: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [
            f"{self.label}:{blanks(code_block(self.code), itertools.count(1))}",
            self.extra,
        ]
