import json
import sys
from pathlib import Path

import pytest
from flash_cards.anki_utilities.commands.build_apkg import main
from flash_cards.anki_utilities.decks.deck_converter import DeckConverter
from flash_cards.anki_utilities.decks.deck_json import load_deck_json
from flash_cards.anki_utilities.decks.deck_reader import read_deck
from flash_cards.anki_utilities.packaging.package_builder import build

DECK = Path(__file__).parent / "data" / "build_deck.json"
BUILT = {"notes": 2, "cards": 2, "deck": "Test::Base", "basic": 1, "cloze": 1}
VERIFIED = {
    "notes": 2,
    "cards": 2,
    "decks": {"Test::Base": 2},
    "notetypes": ["Basic (skill: front/back/extra)", "Cloze (skill)"],
    "untagged": 0,
    "cloze_render_ok": True,
    "missing_media": 0,
}


def test_an_unchanged_base_skips_the_package_and_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base, deck, output = (str(tmp_path / name) for name in ("b.apkg", "d.json", "o"))
    _ = build(load_deck_json(DECK), base)
    _ = Path(deck).write_text(DeckConverter(read_deck(base)).to_json())
    arguments = ["build-apkg", deck, "-o", output, "--base", base, "--verify"]
    monkeypatch.setattr(sys, "argv", arguments)
    main()
    assert json.loads(capsys.readouterr().out)["unchanged"] == 2


def test_reports_korean_as_readable_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base, empty = str(tmp_path / "base.apkg"), tmp_path / "empty.json"
    _ = build([{"fields": ["눈", "eye"], "tags": []}], base)
    _ = empty.write_text('{"notes": []}')
    arguments = ["build-apkg", str(empty), "-o", str(tmp_path / "o"), "--base", base]
    monkeypatch.setattr(sys, "argv", arguments)
    main()
    assert '"front": "눈"' in capsys.readouterr().out


def test_exits_with_the_reason_when_a_note_is_unsafe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = str(tmp_path / "base.apkg")
    _ = build(load_deck_json(DECK), base)
    arguments = ["build-apkg", str(DECK), "-o", "unused.apkg", "--base", base]
    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises(SystemExit, match="existing note without its guid"):
        main()


@pytest.mark.parametrize(
    ("flags", "reports"), [([], [BUILT]), (["--verify"], [BUILT, VERIFIED])]
)
def test_prints_a_report_per_step(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
    reports: list[dict[str, object]],
) -> None:
    output = str(tmp_path / "deck.apkg")
    arguments = [str(DECK), "-o", output, "--deck", "Test::Base", *flags]
    monkeypatch.setattr(sys, "argv", ["build-apkg", *arguments])
    main()
    expected = "".join(json.dumps(report, indent=2) + "\n" for report in reports)
    assert capsys.readouterr().out == expected
