from pathlib import Path

from flash_cards.text_to_speech.voice_assets import VoiceAssets


def test_copies_espeak_data_once(tmp_path: Path) -> None:
    assets = VoiceAssets(tmp_path)
    copied = assets.copy_espeak_data_to_short_path()
    assert (copied / "phontab").is_file()
    marker = copied / "marker"
    marker.touch()
    assert assets.copy_espeak_data_to_short_path() == copied
    assert marker.exists()
    assert list(tmp_path.iterdir()) == [copied]
