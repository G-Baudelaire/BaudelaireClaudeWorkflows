from pathlib import Path

import pytest
from flash_cards.text_to_speech import synthesizer
from flash_cards.text_to_speech.audio_cache import AudioCache


class FakeSynthesizer:
    def __init__(self, directory: Path) -> None:
        self.cache: AudioCache = AudioCache(directory)

    def synthesize(self, korean: str, speed: float) -> Path:
        path = self.cache.get_path(korean, speed)
        _ = path.write_bytes(f"{korean} at {speed}".encode())
        return path


@pytest.fixture(autouse=True)
def fake_synthesizer(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeSynthesizer(tmp_path_factory.mktemp("audio"))
    monkeypatch.setattr(synthesizer, "Synthesizer", lambda: fake)
