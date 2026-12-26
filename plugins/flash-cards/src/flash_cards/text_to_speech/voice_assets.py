import shutil
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import final

import piper
from piper.download_voices import download_voice


@final
@dataclass(frozen=True)
class VoiceAssets:
    root: Path

    def fetch_model(self, voice: str) -> Path:
        voices = self.root / "voices"
        voices.mkdir(parents=True, exist_ok=True)
        download_voice(voice, voices)
        return voices / f"{voice}.onnx"

    def copy_espeak_data_to_short_path(self) -> Path:
        target = self.root / f"espeak-ng-data-{version('piper-tts')}"
        if not target.exists():
            partial = target.with_suffix(".tmp")
            shutil.rmtree(partial, ignore_errors=True)
            bundled = Path(piper.__file__).parent / "espeak-ng-data"
            _ = shutil.copytree(bundled, partial)
            _ = partial.rename(target)
        return target
