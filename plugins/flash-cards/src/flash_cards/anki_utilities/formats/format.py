from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

from ..note_type import NoteType


@dataclass(frozen=True, kw_only=True)
class Format:
    """A fact laid out as one note."""

    notetype: ClassVar[NoteType]
    tags: Sequence[str]

    def fields(self) -> list[str]:
        raise NotImplementedError

    def to_note(self) -> dict[str, Any]:
        return {
            "fields": self.fields(),
            "tags": list(self.tags),
            "notetype": self.notetype,
        }
