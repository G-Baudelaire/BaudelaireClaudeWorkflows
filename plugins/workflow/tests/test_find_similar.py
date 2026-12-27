import sqlite3
import textwrap
from contextlib import closing
from pathlib import Path

import pytest

from plugins.workflow.hooks.find_similar import search
from plugins.workflow.tests.results import assert_silent, list_pairs
from plugins.workflow.tests.samples import ADD, LOAD_DECK, READ_DECK
from plugins.workflow.tests.temporary_repo import TemporaryRepo

WRAPPED = "def make_read_deck():\n" + textwrap.indent(READ_DECK, "    ")
STOP_AFTER_ONE = """
CREATE TABLE vectors (key PRIMARY KEY, vector);
CREATE TRIGGER stop BEFORE INSERT ON vectors
WHEN (SELECT count(*) FROM vectors) = 1
BEGIN SELECT RAISE(ABORT, 'stopped'); END;
"""


class Searcher:
    def __init__(self, repo: TemporaryRepo, tools: Path) -> None:
        self.repo: TemporaryRepo = repo
        self.tools: Path = tools

    def compare_all(self) -> list[str]:
        return self.list_matches(None)

    def compare_new(self) -> list[str]:
        return self.list_matches(self.repo.find_commit("origin/main"))

    def list_matches(self, commit: str | None) -> list[str]:
        _, pairs = search(self.tools, self.repo.vectors, commit)
        return [f"{function} ~ {match}" for _, function, match in pairs]


@pytest.fixture
def searcher(
    small_repo: TemporaryRepo, plugin_data: Path, monkeypatch: pytest.MonkeyPatch
) -> Searcher:
    monkeypatch.chdir(small_repo.path)
    return Searcher(small_repo, plugin_data / "tools")


def test_compares_a_new_function_with_existing_ones(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", ADD + "\n\n" + READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    assert searcher.compare_new() == ["notes.py:1 load_deck ~ deck.py:5 read_deck"]


def test_compares_a_changed_function(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.add_to_main("notes.py", ADD)
    small_repo.write("notes.py", LOAD_DECK)
    assert searcher.compare_new() == ["notes.py:1 load_deck ~ deck.py:1 read_deck"]


def test_compares_new_functions_with_each_other_once(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.write("deck.py", READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    assert searcher.compare_new() == ["deck.py:1 read_deck ~ notes.py:1 load_deck"]


def test_lists_a_copy_of_an_existing_function(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.write("copy.py", READ_DECK)
    small_repo.write("deck.py", READ_DECK + "\n\n" + ADD)
    assert searcher.compare_new() == ["copy.py:1 read_deck ~ deck.py:1 read_deck"]


def test_lists_a_copy_pasted_into_the_same_file(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    first = "class A:\n" + textwrap.indent(READ_DECK, "    ")
    small_repo.add_to_main("deck.py", first)
    small_repo.write("deck.py", first + "\n\n" + first.replace("A", "B"))
    assert len(searcher.compare_new()) == 1


def test_lists_a_copy_of_a_moved_function(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    _ = (small_repo.path / "deck.py").rename(small_repo.path / "moved.py")
    small_repo.write("pasted.py", READ_DECK)
    assert searcher.compare_new() == ["pasted.py:1 read_deck ~ moved.py:1 read_deck"]


def test_ignores_similar_functions_already_on_main(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.add_to_main("notes.py", LOAD_DECK)
    small_repo.write("notes.py", LOAD_DECK + "\n\n" + ADD)
    assert searcher.compare_new() == []


def test_ignores_a_moved_function(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.add_to_main("notes.py", LOAD_DECK)
    _ = (small_repo.path / "notes.py").rename(small_repo.path / "moved.py")
    assert searcher.compare_new() == []


def test_ignores_a_function_similar_to_the_one_around_it(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.write("deck.py", WRAPPED)
    assert searcher.compare_new() == []


def test_ignores_line_endings(small_repo: TemporaryRepo, searcher: Searcher) -> None:
    both = (READ_DECK + "\n\n" + LOAD_DECK).replace("\n", "\r\n")
    small_repo.add_to_main(".gitattributes", "*.py text eol=crlf\n")
    small_repo.add_to_main("deck.py", both)
    small_repo.write("deck.py", both + "X = 1\r\n")
    assert searcher.compare_new() == []


def test_compares_test_helpers_but_not_tests(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.write("test_a.py", LOAD_DECK.replace("load_deck", "test_load_deck"))
    small_repo.write("test_b.py", LOAD_DECK)
    assert searcher.compare_new() == ["test_b.py:1 load_deck ~ deck.py:1 read_deck"]


def test_lists_at_most_three_matches_for_a_function(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    for number in range(5):
        small_repo.add_to_main(f"deck{number}.py", READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    assert len(searcher.compare_new()) == 3


def test_skips_ignored_and_broken_files(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.write("ignored.py", READ_DECK)
    small_repo.write("broken.py", READ_DECK + "def (:\n")
    small_repo.write("notes.py", LOAD_DECK)
    assert searcher.compare_new() == []


def test_ignores_links(small_repo: TemporaryRepo, searcher: Searcher) -> None:
    small_repo.write("deck.py", READ_DECK)
    (small_repo.path / "link.py").symlink_to("deck.py")
    assert searcher.compare_all() == []


@pytest.mark.parametrize(
    "start, encoding", [("", "utf-8-sig"), ("# coding: latin-1\nX = 'é'\n", "latin-1")]
)
def test_reads_other_encodings(
    small_repo: TemporaryRepo, searcher: Searcher, start: str, encoding: str
) -> None:
    small_repo.write("deck.py", READ_DECK)
    _ = (small_repo.path / "load.py").write_text(start + LOAD_DECK, encoding=encoding)
    assert len(searcher.compare_all()) == 1


def test_lists_the_highest_scores_first(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.write("a.py", READ_DECK)
    small_repo.write("b.py", LOAD_DECK)
    small_repo.write("c.py", LOAD_DECK)
    _, pairs = search(searcher.tools, small_repo.vectors)
    scores = [score for score, _, _ in pairs]
    assert len(set(scores)) > 1
    assert scores == sorted(scores, reverse=True)


def test_reuses_saved_vectors(
    small_repo: TemporaryRepo, searcher: Searcher, tmp_path: Path
) -> None:
    small_repo.write("deck.py", READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    expected = searcher.compare_all()
    searcher.tools = tmp_path
    assert expected == ["deck.py:1 read_deck ~ notes.py:1 load_deck"]
    assert searcher.compare_all() == expected
    small_repo.write("add.py", ADD)
    with pytest.raises(Exception, match=r"model\.onnx"):
        _ = searcher.compare_all()


def test_carries_on_after_an_interruption(
    small_repo: TemporaryRepo, searcher: Searcher
) -> None:
    small_repo.write("deck.py", READ_DECK)
    small_repo.write("load.py", LOAD_DECK)
    with closing(sqlite3.connect(small_repo.vectors, autocommit=True)) as database:
        _ = database.executescript(STOP_AFTER_ONE)
        with pytest.raises(sqlite3.IntegrityError, match="stopped"):
            _ = searcher.compare_all()
        saved = database.execute("SELECT count(*) FROM vectors")
        assert saved.fetchone() == (1,)
        _ = database.execute("DROP TRIGGER stop")
    assert len(searcher.compare_all()) == 1


def test_the_script_compares_the_whole_repo_and_lists_the_best_first(
    small_repo: TemporaryRepo,
) -> None:
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.add_to_main("load.py", LOAD_DECK)
    small_repo.add_to_main("notes.py", LOAD_DECK)
    pairs = list_pairs(small_repo.find_similar())
    assert pairs[0] == "load.py:1 load_deck ~ notes.py:1 load_deck"
    assert len(pairs) == 3


def test_the_script_says_how_to_fix_a_damaged_database(
    small_repo: TemporaryRepo,
) -> None:
    small_repo.write("deck.py", READ_DECK)
    _ = small_repo.vectors.write_text("not a database" * 100)
    output = small_repo.find_similar().stdout
    assert "could not run" in output
    assert "Delete" in output
    assert "functions.db" in output


def test_the_script_does_nothing_before_setup(small_repo: TemporaryRepo) -> None:
    small_repo.config.unlink()
    assert_silent(small_repo.find_similar())


def test_a_worktree_shares_the_saved_vectors(
    small_repo: TemporaryRepo, tmp_path: Path
) -> None:
    ticket = tmp_path / "ticket"
    small_repo.git("worktree", "add", "-q", "-b", "ticket", str(ticket))
    small_repo.path = ticket
    small_repo.write("deck.py", READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    assert list_pairs(small_repo.find_similar())
    assert small_repo.vectors.exists()
    assert not (ticket / ".claude.local").exists()
