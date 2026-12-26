import itertools
from collections.abc import Sequence
from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import blanks, bullets


@final
@dataclass(frozen=True, kw_only=True)
class PropertyList(Format):
    """A lead-in, then a list with one blank per item. Label every item so each blank asks
    a clear question (`Time: {{O(n)}}`), and put the reason or exception in Extra.

    Good for: complexity, axioms, invariants, and the parts of a definition. Use it
    instead of a basic card whose back is a list.
    """

    notetype = NoteType.CLOZE

    lead_in: str
    items: Sequence[str]
    ordered: bool = False
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        items = blanks(bullets(self.items, ordered=self.ordered), itertools.count(1))
        return [f"{self.lead_in}:{items}", self.extra]
