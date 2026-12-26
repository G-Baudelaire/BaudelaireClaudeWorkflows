from dataclasses import dataclass
from typing import final, override

from ..notetypes.note_type import NoteType
from .format import Format

NO_AUDIO = ("", "")


@final
@dataclass(frozen=True, kw_only=True)
class KoreanVocab(Format):
    notetype = NoteType.KOREAN_VOCAB

    english: str
    korean: str
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        return [self.english, self.korean, *NO_AUDIO, self.extra]
