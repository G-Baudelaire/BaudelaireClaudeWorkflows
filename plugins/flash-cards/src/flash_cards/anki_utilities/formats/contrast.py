from collections.abc import Mapping
from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import bullets


@final
@dataclass(frozen=True, kw_only=True)
class Contrast(Format):
    """The front names the items (`A vs B` unless a question is given), and the back
    gives one line per item in the same order. Two items are separated by `<br>`, three
    or more go in a list.

    Good for: pairs that get confused (`UNION` and `UNION ALL`, `loc` and `iloc`).
    """

    notetype = NoteType.BASIC

    items: Mapping[str, str]
    question: str = ""
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        lines = [f"{name}: {meaning}" for name, meaning in self.items.items()]
        back = "<br>".join(lines) if len(lines) == 2 else bullets(lines)
        return [self.question or " vs ".join(self.items), back, self.extra]
