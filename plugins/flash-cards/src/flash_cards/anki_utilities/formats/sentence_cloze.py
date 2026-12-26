import itertools
from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import blanks


@final
@dataclass(frozen=True, kw_only=True)
class SentenceCloze(Format):
    """One sentence with one to three blanks, where the rest of the sentence is the cue.
    Extra gives the reason or the contrast.

    Good for: two facts that belong together and short classifications. A sentence with
    one blank and no real context is a ConceptQuestion in disguise.
    """

    notetype = NoteType.CLOZE

    text: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [blanks(self.text, itertools.count(1)), self.extra]
