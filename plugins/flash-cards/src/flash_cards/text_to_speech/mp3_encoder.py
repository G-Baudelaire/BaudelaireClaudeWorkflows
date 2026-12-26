import shutil
import subprocess
from pathlib import Path

INPUT_OPTIONS = ("-loglevel", "error", "-y", "-f", "wav", "-i", "pipe:0")
OUTPUT_OPTIONS = ("-codec:a", "libmp3lame", "-q:a", "4", "-f", "mp3")


def require_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise SystemExit(
            "ffmpeg not found on PATH - install it with `brew install ffmpeg`"
        )


def encode_mp3(wav: bytes, path: Path) -> None:
    partial = path.with_suffix(".tmp")
    command = ("ffmpeg", *INPUT_OPTIONS, *OUTPUT_OPTIONS, partial)
    _ = subprocess.run(command, input=wav, check=True)
    _ = partial.replace(path)
