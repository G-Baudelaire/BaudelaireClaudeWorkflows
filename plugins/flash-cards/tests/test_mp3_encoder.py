import subprocess
from pathlib import Path

import pytest
from flash_cards.text_to_speech.mp3_encoder import encode_mp3


def write_output(command: tuple[str | Path, ...], **_options: object) -> None:
    _ = Path(command[-1]).write_bytes(b"audio")


def fail_midway(command: tuple[str | Path, ...], **_options: object) -> None:
    write_output(command)
    raise subprocess.CalledProcessError(1, "ffmpeg")


def test_interrupted_encoding_leaves_no_mp3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(subprocess, "run", fail_midway)
    path = tmp_path / "clip.mp3"
    with pytest.raises(subprocess.CalledProcessError):
        encode_mp3(b"wav", path)
    assert not path.exists()


def test_finished_encoding_leaves_only_the_mp3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(subprocess, "run", write_output)
    path = tmp_path / "clip.mp3"
    encode_mp3(b"wav", path)
    assert path.read_bytes() == b"audio"
    assert list(tmp_path.iterdir()) == [path]
