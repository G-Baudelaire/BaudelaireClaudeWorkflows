import shutil
import wave
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest
from flash_cards.text_to_speech import synthesizer
from flash_cards.text_to_speech.mp3_encoder import require_ffmpeg
from flash_cards.text_to_speech.synthesizer import Synthesizer
from flash_cards.text_to_speech.voice_assets import VoiceAssets
from piper import PiperVoice, SynthesisConfig


class FakeVoice:
    def __init__(self) -> None:
        self.config: SimpleNamespace = SimpleNamespace(length_scale=1.2)
        self.calls: list[tuple[str, float | None]] = []

    def synthesize_wav(
        self, text: str, wav_file: wave.Wave_write, syn_config: SynthesisConfig
    ) -> None:
        wav_file.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
        self.calls.append((text, syn_config.length_scale))


def always(value: object) -> Callable[..., object]:
    def respond(*_args: object, **_options: object) -> object:
        return value

    return respond


def write_bytes(wav: bytes, path: Path) -> None:
    _ = path.write_bytes(wav)


@pytest.fixture
def voice(monkeypatch: pytest.MonkeyPatch) -> FakeVoice:
    fake = FakeVoice()
    monkeypatch.setattr(synthesizer, "require_ffmpeg", always(None))
    monkeypatch.setattr(synthesizer, "encode_mp3", write_bytes)
    monkeypatch.setattr(VoiceAssets, "fetch_model", always(Path("model")))
    monkeypatch.setattr(
        VoiceAssets, "copy_espeak_data_to_short_path", always(Path("data"))
    )
    monkeypatch.setattr(PiperVoice, "load", always(fake))
    return fake


def test_speaks_normalised_text_at_the_requested_speed(
    tmp_path: Path, voice: FakeVoice
) -> None:
    path = Synthesizer(root=tmp_path).synthesize("안녕(하세요)", 0.6)
    assert path == tmp_path / "audio" / "ko_e9a95de0add7_s060.mp3"
    assert path.read_bytes().startswith(b"RIFF")
    assert voice.calls == [("안녕하세요", pytest.approx(2.0))]


def test_reuses_cached_audio(tmp_path: Path, voice: FakeVoice) -> None:
    speaker = Synthesizer(root=tmp_path)
    assert speaker.synthesize("물", 1.0) == speaker.synthesize("물", 1.0)
    assert len(voice.calls) == 1


def test_reports_missing_ffmpeg(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", always(None))
    with pytest.raises(SystemExit, match="ffmpeg not found"):
        require_ffmpeg()
