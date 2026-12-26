import json
import sys
from collections.abc import Callable
from pathlib import Path

import pytest
from flash_cards.anki_utilities.commands.anki_io import main
from flash_cards.anki_utilities.decks.deck_reader import read_deck
from flash_cards.anki_utilities.formats import Deck
from flash_cards.anki_utilities.formats.examples import EXAMPLES

HEADER = "#separator:tab\n#html:true\n#tags column:3\n"
TEXT = HEADER + '사과\t"an ""apple""\nred"\tkorean::food noun\n물\twater\t\n'
STATS: dict[str, object] = {
    "notes": 2,
    "header": {"separator": "tab", "html": "true", "tags column": "3"},
    "column_counts": {"3": 2},
    "tagged_notes": 1,
    "untagged_notes": 1,
    "distinct_tags": {"korean::food": 1, "noun": 1},
    "duplicate_fronts": [],
    "empty_backs": 0,
}

type Run = Callable[..., None]


@pytest.fixture
def run(monkeypatch: pytest.MonkeyPatch) -> Run:
    def run_command(*args: object) -> None:
        monkeypatch.setattr(sys, "argv", ["anki-io", *map(str, args)])
        main()

    return run_command


@pytest.fixture
def deck_path(tmp_path: Path) -> Path:
    path = tmp_path / "deck.txt"
    _ = path.write_text(TEXT, encoding="utf-8")
    return path


def test_text_survives_a_round_trip_through_json(
    run: Run, deck_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    json_path, text_path = tmp_path / "deck.json", tmp_path / "out.txt"
    run("to-json", deck_path, "-o", json_path)
    run("from-json", json_path, "-o", text_path)
    assert text_path.read_text(encoding="utf-8") == TEXT
    assert capsys.readouterr().out == (
        f"2 notes -> {json_path}\n2 notes -> {text_path}\n"
    )


def test_identity_columns_survive_a_round_trip(run: Run, tmp_path: Path) -> None:
    header = "#separator:tab\n#html:true\n#guid column:1\n#notetype column:2\n"
    text = (
        f'{header}#deck column:3\n#tags column:6\n"#g"\t"Basic"\t"D"\t"a"\t"b"\t"t"\n'
    )
    paths = [tmp_path / name for name in ("in.txt", "deck.json", "out.txt")]
    _ = paths[0].write_text(text, encoding="utf-8")
    run("to-json", paths[0], "-o", paths[1])
    run("from-json", paths[1], "-o", paths[2])
    assert paths[2].read_text(encoding="utf-8") == text
    run("validate", paths[2])


def test_prints_json_without_an_output_path(
    run: Run, deck_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run("to-json", deck_path)
    out = capsys.readouterr().out
    assert "사과" in out
    assert json.loads(out)["notes"][1] == {
        "index": 1,
        "fields": ["물", "water"],
        "tags": [],
    }


def test_from_json_needs_an_output_path(run: Run, deck_path: Path) -> None:
    with pytest.raises(SystemExit, match="from-json needs -o/--output"):
        run("from-json", deck_path)


def test_prints_stats(
    run: Run, deck_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run("stats", deck_path)
    assert json.loads(capsys.readouterr().out) == STATS


def test_validates_a_clean_deck(
    run: Run, deck_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run("validate", deck_path)
    stats, verdict = capsys.readouterr().out.split("\n\n")
    assert json.loads(stats) == STATS
    assert verdict == "OK: file re-parses cleanly.\n"


def test_validate_lists_every_problem(
    run: Run, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "deck.txt"
    _ = path.write_text("a\tb\na\t \nc\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="1"):
        run("validate", path)
    assert capsys.readouterr().out.split("\n\n")[1] == (
        "PROBLEMS:\n"
        "  - inconsistent column counts: {2: 2, 1: 1}\n"
        "  - 2 note(s) with an empty second field\n"
        "  - 1 duplicate first field(s)\n"
        "  - no header directives — Anki will guess the separator\n"
    )


def test_exports_tags_from_a_generated_deck(run: Run, tmp_path: Path) -> None:
    json_path, text_path = tmp_path / "deck.json", tmp_path / "out.txt"
    Deck("Examples", EXAMPLES).write(json_path)
    run("from-json", json_path, "-o", text_path)
    run("validate", text_path)
    notes = read_deck(str(text_path)).notes
    assert [note.tags for note in notes] == [tuple(e.tags) for e in EXAMPLES]
    assert len({len(note.fields) for note in notes}) == 1


def test_rejects_unknown_commands(run: Run, deck_path: Path) -> None:
    with pytest.raises(SystemExit, match="2"):
        run("explode", deck_path)
