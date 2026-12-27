from pathlib import Path

from plugins.workflow.tests.results import assert_silent, list_pairs
from plugins.workflow.tests.samples import ADD, LOAD_DECK, LONG, READ_DECK
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_reports_everything_at_once(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1")
    repo.write("a.py", LONG + "import os  # noqa\n")
    repo.write("ruff.toml", "")
    output = repo.review().stdout
    assert output.startswith(f"Branch point: {repo.find_commit('main')}")
    assert "a.py:1:1: CFQ001" in output
    assert "bad style" in output
    assert output.count("a.py: # noqa") == 1
    assert "Linter settings changed on this branch:\nruff.toml" in output


def test_leaves_the_count_of_attempts_alone(repo: TemporaryRepo) -> None:
    repo.fail_twice()
    assert "bad style" in repo.review().stdout
    assert repo.finish(stop_hook_active=True).returncode == 0


def test_lists_silenced_checks_even_after_they_passed(repo: TemporaryRepo) -> None:
    repo.write("a.rs", "#![allow(dead_code)]\n")
    for _ in range(2):
        output = repo.review().stdout
        assert "Finish checks: nothing failed" in output
        assert output.count("a.rs: #![allow(dead_code)]") == 1
    assert_silent(repo.finish())


def test_reports_skipped_checks(repo: TemporaryRepo) -> None:
    repo.configure("no-such-tool")
    repo.delete("old.json")
    assert "no-such-tool could not run" in repo.review().stdout


def test_lists_existing_functions_similar_to_a_new_one(
    small_repo: TemporaryRepo,
) -> None:
    small_repo.add_to_main("deck.py", ADD + "\n\n" + READ_DECK)
    small_repo.write("notes.py", LOAD_DECK)
    pairs = list_pairs(small_repo.review())
    assert pairs == ["notes.py:1 load_deck ~ deck.py:5 read_deck"]


def test_compares_functions_since_a_given_commit(small_repo: TemporaryRepo) -> None:
    start = small_repo.find_commit("HEAD")
    small_repo.add_to_main("deck.py", READ_DECK)
    small_repo.add_to_main("load.py", LOAD_DECK)
    assert list_pairs(small_repo.review()) == []
    pairs = list_pairs(small_repo.review(start))
    assert pairs == ["deck.py:1 read_deck ~ load.py:1 load_deck"]


def test_reports_an_unknown_commit(repo: TemporaryRepo) -> None:
    output = repo.review("no-such-commit").stdout
    assert "Similar functions: could not run" in output


def test_carries_on_without_the_model(repo: TemporaryRepo) -> None:
    repo.write("a.py", READ_DECK + "import os  # noqa\n")
    repo.remove_tools()
    output = repo.review().stdout
    assert "Similar functions: could not run" in output
    assert "a.py: # noqa" in output


def test_checks_nothing_when_switched_off(repo: TemporaryRepo) -> None:
    repo.env["CODING_STANDARDS"] = "off"
    repo.write("a.py", LONG)
    assert_silent(repo.review())


def test_does_nothing_before_setup(repo: TemporaryRepo) -> None:
    repo.config.unlink()
    repo.write("a.py", LONG)
    assert_silent(repo.review())


def test_does_nothing_outside_a_repo(repo: TemporaryRepo, tmp_path: Path) -> None:
    repo.path = tmp_path
    repo.write("a.py", LONG)
    assert_silent(repo.review())


def test_says_when_the_base_branch_does_not_exist(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=trunk\n")
    output = repo.review().stdout
    assert "Finish checks: could not run" in output
    assert "No commit is shared with trunk" in output
