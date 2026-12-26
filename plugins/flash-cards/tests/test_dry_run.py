import json
import sys
from pathlib import Path

import pytest
from anki.collection import Collection
from flash_cards.anki_utilities.commands.dry_run import main
from flash_cards.anki_utilities.decks.deck_json import NoteJson
from flash_cards.anki_utilities.notetypes.note_type import NoteType
from flash_cards.anki_utilities.notetypes.notetype_installer import NotetypeInstaller
from flash_cards.anki_utilities.notetypes.notetype_specs import load_notetypes
from flash_cards.anki_utilities.packaging.package_builder import build
from flash_cards.anki_utilities.rehearsal.import_rehearsal import rehearse_import

SPEC = load_notetypes()[NoteType.KOREAN_VOCAB]


def make_note(audio: str = "") -> NoteJson:
    fields = ["Water", "물", audio, "", ""]
    return {"fields": fields, "tags": ["korean"], "notetype": NoteType.KOREAN_VOCAB}


@pytest.fixture
def package(tmp_path: Path) -> str:
    path = str(tmp_path / "deck.apkg")
    _ = build([make_note()], path)
    return path


@pytest.fixture
def collection_path(tmp_path: Path) -> str:
    path = str(tmp_path / "collection.anki2")
    collection = Collection(path)
    _ = NotetypeInstaller(collection).install(SPEC)
    collection.close()
    return path


def test_clean_import_leaves_the_original_untouched(
    collection_path: str, package: str
) -> None:
    original = Path(collection_path).read_bytes()
    report = rehearse_import(collection_path, package)
    assert report == {"new": 1, "updated": 0, "duplicate": 0, "problems": []}
    assert Path(collection_path).read_bytes() == original


def test_reports_a_forked_note_type(tmp_path: Path, package: str) -> None:
    path = str(tmp_path / "other.anki2")
    collection = Collection(path)
    _ = NotetypeInstaller(collection).install({**SPEC, "id": SPEC["id"] + 1})
    collection.close()
    assert rehearse_import(path, package)["problems"] == ["1 note type(s) forked"]


def test_reports_missing_media(tmp_path: Path, collection_path: str) -> None:
    package = str(tmp_path / "silent.apkg")
    _ = build([make_note("[sound:missing.mp3]")], package)
    problems = rehearse_import(collection_path, package)["problems"]
    assert problems == ["1 media file(s) missing from the package"]


def test_exits_with_an_error_when_there_are_problems(
    tmp_path: Path,
    collection_path: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    package = str(tmp_path / "silent.apkg")
    _ = build([make_note("[sound:missing.mp3]")], package)
    monkeypatch.setattr(sys, "argv", ["dry-run-apkg", collection_path, package])
    with pytest.raises(SystemExit, match="1"):
        main()
    report = rehearse_import(collection_path, package)
    assert capsys.readouterr().out == json.dumps(report, indent=2) + "\n"
