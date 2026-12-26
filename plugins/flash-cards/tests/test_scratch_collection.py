from pathlib import Path

import pytest
from flash_cards.anki_utilities.anki_collection.scratch_collection import (
    open_scratch_collection,
)


def test_removes_the_directory_and_closes_the_collection() -> None:
    with open_scratch_collection() as collection:
        directory = Path(collection.path).parent
        assert directory.exists()
    assert not directory.exists()
    assert collection.db is None


def test_cleans_up_after_an_error() -> None:
    directories: list[Path] = []
    with pytest.raises(ValueError, match="boom"), open_scratch_collection() as opened:
        directories.append(Path(opened.path).parent)
        raise ValueError("boom")
    assert not directories[0].exists()
