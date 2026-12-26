from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING, final

from anki.collection import Collection
from anki.notes import Note

from ...text_to_speech.text_normalisation import build_speech_text

if TYPE_CHECKING:
    from ...text_to_speech.synthesizer import Synthesizer

NORMAL_SPEED = 1.0
SLOW_SPEED = 0.6
AUDIO_FIELDS = ("Audio", "AudioSlow")


@final
class NoteNarrator:
    def __init__(self, collection: Collection) -> None:
        self._media = collection.media

    def narrate(self, note: Note) -> None:
        if not _is_voiced(note):
            return
        if not note["Audio"]:
            note["Audio"] = f"[sound:{self._add_clip(note, NORMAL_SPEED)}]"
        if not note["AudioSlow"]:
            clip = self._add_clip(note, SLOW_SPEED)
            note["AudioSlow"] = f'<audio src="{clip}" preload="none"></audio>'

    def renew(self, note: Note, before: dict[str, str]) -> None:
        if _is_voiced(note) and _sounds_different(note, before):
            for name in AUDIO_FIELDS:
                note[name] = "" if note[name] == before.get(name) else note[name]
        self.narrate(note)

    def _add_clip(self, note: Note, speed: float) -> str:
        clip = self._synthesizer.synthesize(note["Korean"], speed)
        return self._media.add_file(str(clip))

    @cached_property
    def _synthesizer(self) -> Synthesizer:
        from ...text_to_speech.synthesizer import Synthesizer

        return Synthesizer()


def _is_voiced(note: Note) -> bool:
    return {"Korean", *AUDIO_FIELDS} <= set(note.keys())


def _sounds_different(note: Note, before: dict[str, str]) -> bool:
    old = build_speech_text(before.get("Korean", ""))
    return build_speech_text(note["Korean"]) != old
