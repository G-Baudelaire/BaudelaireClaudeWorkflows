from pathlib import Path

import pytest
from flash_cards.text_to_speech.audio_cache import AudioCache, build_audio_filename


@pytest.mark.parametrize(
    ("speed", "expected"),
    [(1.0, "ko_e9a95de0add7.mp3"), (0.6, "ko_e9a95de0add7_s060.mp3")],
)
def test_filenames_stay_stable(speed: float, expected: str) -> None:
    assert build_audio_filename("안녕하세요", speed) == expected


def test_creates_its_directory(tmp_path: Path) -> None:
    directory = tmp_path / "cache" / "audio"
    path = AudioCache(directory).get_path("안녕하세요", 1.0)
    assert directory.is_dir()
    assert path == directory / "ko_e9a95de0add7.mp3"
