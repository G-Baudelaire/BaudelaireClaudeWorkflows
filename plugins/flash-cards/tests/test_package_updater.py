from collections.abc import Callable, Generator
from pathlib import Path
from typing import cast

import pytest
from anki.collection import (
    Collection,
    ImportAnkiPackageOptions,
    ImportAnkiPackageRequest,
)
from anki.import_export_pb2 import ImportResponse
from flash_cards.anki_utilities.decks.deck_json import NoteJson
from flash_cards.anki_utilities.notetypes.notetype_converter import NotetypeConverter
from flash_cards.anki_utilities.notetypes.notetype_installer import NotetypeInstaller
from flash_cards.anki_utilities.notetypes.notetype_specs import load_notetypes
from flash_cards.anki_utilities.packaging.package_updater import update
from flash_cards.anki_utilities.packaging.update_report import UpdateReport
from packages import add_note, export_everything

BASIC = "Basic (skill: front/back/extra)"
REVERSED = "Basic reversed (skill)"
KOREAN = "Korean vocab (skill)"
STOCK_REVERSED = "Basic (and reversed card)"
SLOW = '<audio src="old_s060.mp3" preload="none"></audio>'
REVIEWED = (50, 9)

type Build = Callable[..., UpdateReport]


@pytest.fixture
def home(tmp_path: Path) -> Generator[Collection]:
    collection = Collection(str(tmp_path / "home.anki2"))
    for spec in load_notetypes().values():
        _ = NotetypeInstaller(collection).install(spec)
    yield collection
    collection.close()


@pytest.fixture
def output(tmp_path: Path) -> str:
    return str(tmp_path / "update.apkg")


@pytest.fixture
def build(home: Collection, tmp_path: Path, output: str) -> Build:
    def run(*notes: NoteJson, deck: str | None = None) -> UpdateReport:
        base = str(tmp_path / "base.apkg")
        assert home.db
        _ = home.db.execute("update cards set type=2, queue=2, ivl=50, reps=9")
        _ = home.db.execute("update notes set mod = mod - 100")
        export_everything(home, base)
        return update(list(notes), base, output, deck)

    return run


def load(home: Collection, path: str, merge: bool = False) -> ImportResponse.Log:
    options = ImportAnkiPackageOptions(merge_notetypes=merge)
    request = ImportAnkiPackageRequest(package_path=path, options=options)
    return home.import_anki_package(request).log


def make_source(guid: str, *fields: str, **extra: str) -> NoteJson:
    source = {"guid": guid, "fields": list(fields), "tags": ["t"], **extra}
    return cast(NoteJson, cast(object, source))


def read_history(home: Collection, front: str) -> list[tuple[int, int]]:
    cards = home.get_note(home.find_notes(f'"front:{front}"')[0]).cards()
    return [(card.ivl, card.reps) for card in cards]


def count_parts(home: Collection, name: str) -> tuple[int, int]:
    notetype = home.models.by_name(name)
    assert notetype
    fields = cast(list[object], notetype["flds"])
    return len(fields), len(cast(list[object], notetype["tmpls"]))


def give_the_old_korean_type_its_real_ids(home: Collection) -> None:
    old, new = home.models.by_name(STOCK_REVERSED), home.models.by_name(KOREAN)
    assert old and new
    for parts in ("flds", "tmpls"):
        originals = cast(list[dict[str, int]], old[parts])
        replacements = cast(list[dict[str, int]], new[parts])
        originals[0]["id"], originals[1]["id"] = (
            replacements[1]["id"],
            replacements[0]["id"],
        )
    _ = home.models.update_dict(old)


def test_packages_only_new_and_changed_notes(
    home: Collection, build: Build, output: str
) -> None:
    for guid in "abc":
        _ = add_note(home, BASIC, "D", guid, [guid, "back"])
    sources = [make_source("a", "a", "back"), make_source("b", "b", "edited")]
    report = build(*sources, make_source("", "d", "back", deck="D::New"))
    log = load(home, output)
    assert (report["new"], report["updated"], report["unchanged"]) == (1, 1, 1)
    assert [note["guid"] for note in report["left_out"]] == ["c"]
    assert (len(log.new), len(log.updated), len(log.conflicting)) == (1, 1, 0)
    assert read_history(home, "b") == [REVIEWED]


def test_updates_notes_on_types_the_skill_does_not_own(
    home: Collection, build: Build, output: str
) -> None:
    note = add_note(home, "Basic", "D", "a", ["front", "back"])
    _ = build(make_source("a", "front", "edited", notetype="Basic"))
    assert len(load(home, output).updated) == 1
    assert home.get_note(note.id).fields == ["front", "edited"]
    assert not home.models.by_name("Basic+")


def test_changed_tags_count_as_a_change(home: Collection, build: Build) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back"])
    source = make_source("a", "a", "back")
    source["tags"] = ["other"]
    assert build(source)["updated"] == 1


def test_writes_nothing_when_nothing_changed(
    home: Collection, build: Build, output: str
) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back"])
    _ = Path(output).write_text("stale")
    report = build(make_source("a", "a", "back"))
    assert report["next_steps"] == ["Nothing to update: no package was written."]
    assert not Path(output).exists()


def test_lists_existing_cards_to_move_by_hand(home: Collection, build: Build) -> None:
    note = add_note(home, BASIC, "D", "a", ["a", "back"])
    steps = build(make_source("a", "a", "back", deck="E"))["next_steps"]
    assert steps[1].endswith(f"Move these to 'E': nid:{note.id}")


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (make_source("z", "new", "back"), "guid not in the base deck"),
        (make_source("", "A?", "back"), "existing note without its guid"),
        (make_source("", "new", "back"), "no deck for new note 'new'"),
        (make_source("a", "a", "b", "c", "d"), "more than its type's 3 fields"),
        (make_source("a", "a", "b", notetype="Odd"), "unknown note type 'Odd'"),
    ],
)
def test_stops_on_unsafe_notes(
    home: Collection, build: Build, source: NoteJson, message: str
) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back"])
    with pytest.raises(ValueError, match=message):
        _ = build(source)


def test_stops_on_a_repeated_guid(home: Collection, build: Build) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back"])
    with pytest.raises(ValueError, match="used by more than one note: a"):
        _ = build(make_source("a", "a", "b"), make_source("a", "a", "c"))


def test_never_overwrites_the_base(tmp_path: Path) -> None:
    path = str(tmp_path / "deck.apkg")
    with pytest.raises(ValueError, match="overwrite the base"):
        _ = update([], path, path)


def test_warns_about_clashes_with_the_edited_deck(
    home: Collection, build: Build
) -> None:
    fields = ["Eye", "눈", "[sound:old.mp3]", SLOW, ""]
    _ = add_note(home, KOREAN, "D", "a", fields)
    new = make_source("", "Snow", "눈", "", "", "", notetype="korean_vocab")
    hinted = make_source("a", "Eye", "눈 [body]", *fields[2:])
    assert len(build(make_source("a", *fields), new, deck="D")["clashes"]) == 1
    assert build(hinted, new, deck="D")["clashes"] == []


@pytest.mark.parametrize(
    ("korean", "kept"), [("눈 [body]", True), ("안구", False), ("눈", True)]
)
def test_renews_audio_only_when_the_korean_sounds_different(
    home: Collection, build: Build, output: str, korean: str, kept: bool
) -> None:
    audio = ["[sound:old.mp3]", SLOW]
    note = add_note(home, KOREAN, "D", "a", ["Eye", "눈", *audio, ""])
    _ = build(make_source("a", "An eye", korean, *audio, ""))
    _ = load(home, output)
    assert (home.get_note(note.id).fields[2:4] == audio) == kept


def test_type_change_keeps_history_and_leaves_the_target_type_alone(
    home: Collection, build: Build, output: str
) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back", "more"])
    _ = add_note(home, BASIC, "D", "b", ["b", "back"])
    report = build(make_source("a", "a", "back", "more", notetype="basic_reversed"))
    assert report["merge_notetypes"] and len(report["next_steps"]) == 4
    assert len(load(home, output, merge=True).updated) == 1
    assert read_history(home, "a") == [REVIEWED, (0, 0)]
    assert read_history(home, "b") == [REVIEWED]
    assert count_parts(home, REVERSED) == (3, 2)
    assert count_parts(home, f"{REVERSED} - from {BASIC}") == (3, 2)


def test_converted_notes_move_onto_the_target_without_losing_anything(
    home: Collection, build: Build, output: str
) -> None:
    note = add_note(home, BASIC, "D", "a", ["a", "back", "more"])
    _ = build(make_source("a", "a", "back", "more", notetype="basic_reversed"))
    _ = load(home, output, merge=True)
    converted, target = home.get_note(note.id), home.models.by_name(REVERSED)
    assert target
    NotetypeConverter(home).move(converted, target)
    _ = home.models.remove(converted.mid)
    assert home.get_note(note.id).fields == ["a", "back", "more"]
    assert read_history(home, "a") == [REVIEWED, (0, 0)]


def test_a_note_awaiting_its_move_is_not_converted_twice(
    home: Collection, build: Build, output: str
) -> None:
    _ = add_note(home, BASIC, "D", "a", ["a", "back", "more"])
    source = make_source("a", "a", "back", "more", notetype="basic_reversed")
    _ = build(source)
    _ = load(home, output, merge=True)
    assert build(source)["unchanged"] == 1


def test_korean_history_follows_its_direction(
    home: Collection, build: Build, output: str
) -> None:
    give_the_old_korean_type_its_real_ids(home)
    note = add_note(home, STOCK_REVERSED, "D", "a", ["눈", "Eye"])
    korean_to_english = note.cards()[0].id
    new = ["Eye", "눈", "", "", ""]
    _ = build(make_source("a", *new, notetype="korean_vocab"))
    _ = load(home, output, merge=True)
    card = home.get_card(korean_to_english)
    assert home.get_note(note.id).fields[:2] == ["Eye", "눈"]
    assert (card.template()["name"], card.reps) == ("KO→EN", 9)


def test_dropping_a_direction_keeps_its_card_until_the_move(
    home: Collection, build: Build, output: str
) -> None:
    _ = add_note(home, REVERSED, "D", "a", ["a", "back"])
    _ = build(make_source("a", "a", "back", "", notetype="basic"))
    _ = load(home, output, merge=True)
    assert read_history(home, "a") == [REVIEWED, REVIEWED]
    assert count_parts(home, BASIC) == (3, 1)


def test_type_change_stops_before_losing_a_field(
    home: Collection, build: Build
) -> None:
    _ = add_note(home, STOCK_REVERSED, "D", "a", ["눈", "Eye"])
    source = make_source("a", "눈", "Eye", notetype="korean_vocab")
    with pytest.raises(ValueError, match=r"would lose \['Front', 'Back'\]"):
        _ = build(source)
    source["fields"] = ["Eye", "눈"]
    with pytest.raises(ValueError, match="give all of its new fields"):
        _ = build(source)


def test_changing_to_cloze_replaces_the_note(
    home: Collection, build: Build, output: str
) -> None:
    old = add_note(home, BASIC, "D::Sub", "a", ["a", "back"])
    _ = add_note(home, BASIC, "D", "b", ["b", "back"])
    cloze = make_source("a", "{{c1::a}}", "", notetype="cloze")
    report = build(cloze, make_source("b", "b", "back", "", notetype="basic_reversed"))
    assert (report["new"], report["updated"]) == (1, 1)
    assert report["next_steps"][-1].endswith(f"delete them: nid:{old.id}")
    log = load(home, output, merge=True)
    assert (len(log.new), len(log.updated), len(log.conflicting)) == (1, 1, 0)
    assert home.find_notes("deck:D::Sub note:Cloze*")
