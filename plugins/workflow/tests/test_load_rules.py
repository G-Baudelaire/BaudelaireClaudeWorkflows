from pathlib import Path

import pytest

from plugins.workflow.tests.results import assert_silent, read_hook_output
from plugins.workflow.tests.temporary_repo import TemporaryRepo


@pytest.mark.parametrize("event", ["SessionStart", "SubagentStart"])
def test_loads_the_rules(repo: TemporaryRepo, event: str) -> None:
    output = read_hook_output(repo.start(event))
    assert output["hookEventName"] == event
    assert "Class names should be nouns." in output["additionalContext"]


def test_loads_only_the_docs_folder_when_switched_off(repo: TemporaryRepo) -> None:
    repo.env["CODING_STANDARDS"] = "off"
    context = read_hook_output(repo.start("SessionStart"))["additionalContext"]
    assert "/.claude.local`" in context
    assert "Class names should be nouns." not in context


def test_says_where_the_private_docs_are(repo: TemporaryRepo) -> None:
    repo.write(".claude.local/docs/adr/0001-a.md", "# A\n")
    repo.write(".claude.local/.scratch/a/spec.md", "# A\n")
    context = read_hook_output(repo.start("SessionStart"))["additionalContext"]
    assert f"live in `{repo.path.resolve()}/.claude.local`" in context
    assert "\n- docs/adr/0001-a.md" in context
    assert "spec.md" not in context


def test_names_the_main_checkouts_docs_in_a_worktree(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    main = repo.path
    repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    repo.path = tmp_path / "ticket"
    context = read_hook_output(repo.start("SubagentStart"))["additionalContext"]
    assert f"{main.resolve()}/.claude.local" in context


def test_does_nothing_before_setup(repo: TemporaryRepo) -> None:
    repo.config.unlink()
    assert_silent(repo.start("SessionStart"))


def test_does_nothing_outside_a_repo(repo: TemporaryRepo, tmp_path: Path) -> None:
    repo.path = tmp_path
    assert_silent(repo.start("SessionStart"))
