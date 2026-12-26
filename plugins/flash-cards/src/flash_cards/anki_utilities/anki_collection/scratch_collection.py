import sqlite3
from collections.abc import Generator
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from anki.collection import Collection


@contextmanager
def open_scratch_collection(source: Path | None = None) -> Generator[Collection]:
    with TemporaryDirectory() as directory:
        path = Path(directory) / "scratch.anki2"
        if source:
            _copy_collection(source, path)
        collection = Collection(str(path))
        try:
            yield collection
        finally:
            collection.close()


def _copy_collection(source: Path, target: Path) -> None:
    uri = f"{source.resolve().as_uri()}?mode=ro"
    with (
        closing(sqlite3.connect(uri, uri=True)) as original,
        closing(sqlite3.connect(target)) as copy,
    ):
        original.backup(copy)
