import wave
from io import BytesIO
from pathlib import Path
from typing import final

from piper import PiperVoice, SynthesisConfig

from .audio_cache import AudioCache
from .mp3_encoder import encode_mp3, require_ffmpeg
from .text_normalisation import build_speech_text
from .voice_assets import VoiceAssets

CACHE_DIR = Path.home() / ".cache" / "korean-flashcards"
VOICE = "ko_KR-kss-medium"


@final
class Synthesizer:
    def __init__(self, voice: str = VOICE, root: Path = CACHE_DIR) -> None:
        require_ffmpeg()
        assets = VoiceAssets(root)
        self._cache = AudioCache(root / "audio")
        self._voice = PiperVoice.load(
            model_path=assets.fetch_model(voice),
            espeak_data_dir=assets.copy_espeak_data_to_short_path(),
        )

    def synthesize(self, korean: str, speed: float) -> Path:
        text = build_speech_text(korean)
        path = self._cache.get_path(text, speed)
        if not path.exists():
            encode_mp3(self._synthesize_wav(text, speed), path)
        return path

    def _synthesize_wav(self, text: str, speed: float) -> bytes:
        buffer = BytesIO()
        length_scale = self._voice.config.length_scale / speed
        config = SynthesisConfig(length_scale=length_scale)
        with wave.open(buffer, "wb") as wav_file:
            _ = self._voice.synthesize_wav(text, wav_file, syn_config=config)
        return buffer.getvalue()
