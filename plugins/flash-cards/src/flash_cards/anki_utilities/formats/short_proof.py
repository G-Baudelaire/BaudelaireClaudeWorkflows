from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format


@final
@dataclass(frozen=True, kw_only=True)
class ShortProof(Format):
    """Why a claim holds, answered as one chain of equalities or implications. Extra
    names the key move in one sentence.

    Good for: proofs of up to about three steps. Split a longer one into a card per lemma.
    """

    notetype = NoteType.BASIC

    question: str
    argument: str
    key_move: str = ""

    @override
    def fields(self) -> list[str]:
        return [self.question, self.argument, self.key_move]
