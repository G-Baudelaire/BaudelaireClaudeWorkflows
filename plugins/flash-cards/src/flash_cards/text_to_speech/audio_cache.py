import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import final


@final
@dataclass(frozen=True)
class AudioCache:
    directory: Path

    def __post_init__(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)

    def get_path(self, text: str, speed: float) -> Path:
        return self.directory / build_audio_filename(text, speed)


def build_audio_filename(text: str, speed: float = 1.0) -> str:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    suffix = "" if speed == 1.0 else f"_s{round(speed * 100):03d}"
    return f"ko_{digest}{suffix}.mp3"
