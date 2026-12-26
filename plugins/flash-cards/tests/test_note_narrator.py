import subprocess
import sys
from pathlib import Path

from anki.collection import Collection, ImportAnkiPackageRequest
from flash_cards.anki_utilities.anki_collection.scratch_collection import (
    open_scratch_collection,
)
from flash_cards.anki_utilities.decks.deck_json import NoteJson
from flash_cards.anki_utilities.notetypes.note_type import NoteType
from flash_cards.anki_utilities.packaging.package_builder import build
from flash_cards.anki_utilities.packaging.package_verifier import verify

NORMAL = "ko_e9a95de0add7.mp3"
SLOW = "ko_e9a95de0add7_s060.mp3"


def make_note(audio: str = "") -> NoteJson:
    fields = ["Hello", "안녕하세요", audio, "", ""]
    return {"fields": fields, "tags": ["korean"], "notetype": NoteType.KOREAN_VOCAB}


def import_fields(collection: Collection, package: str) -> list[str]:
    request = ImportAnkiPackageRequest(package_path=package)
    _ = collection.import_anki_package(request)
    return collection.get_note(collection.find_notes("")[0]).fields


def test_packages_both_clips_with_the_note(tmp_path: Path) -> None:
    package = str(tmp_path / "deck.apkg")
    _ = build([make_note()], package)
    with open_scratch_collection() as collection:
        audio, slow = import_fields(collection, package)[2:4]
        assert audio == f"[sound:{NORMAL}]"
        assert slow == f'<audio src="{SLOW}" preload="none"></audio>'
        assert collection.media.have(NORMAL)
        assert collection.media.have(SLOW)


def test_keeps_audio_already_on_the_note(tmp_path: Path) -> None:
    package = str(tmp_path / "deck.apkg")
    _ = build([make_note("[sound:mine.mp3]")], package)
    with open_scratch_collection() as collection:
        assert import_fields(collection, package)[2] == "[sound:mine.mp3]"
    assert verify(package)["missing_media"] == 1


def test_builder_does_not_load_piper_until_needed() -> None:
    code = (
        "import sys, flash_cards.anki_utilities.packaging.package_builder;"
        "sys.exit('piper' in sys.modules)"
    )
    _ = subprocess.run([sys.executable, "-c", code], check=True)
