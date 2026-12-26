from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format
from .markup import escape


@final
@dataclass(frozen=True, kw_only=True)
class TermMeaning(Format):
    """The bare term in `<code>` on the front, and a short verb phrase for what it does on
    the back. The note type also makes the reverse card, so anything more goes in Extra.

    Good for: commands, keyboard shortcuts, operators and notation.
    """

    notetype = NoteType.BASIC_REVERSED

    term: str
    meaning: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [f"<code>{escape(self.term)}</code>", self.meaning, self.extra]
