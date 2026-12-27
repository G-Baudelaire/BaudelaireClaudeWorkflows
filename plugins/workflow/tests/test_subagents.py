import json
import os
from pathlib import Path
from typing import cast

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo


@pytest.fixture
def failing_repo(repo: TemporaryRepo) -> TemporaryRepo:
    repo.remove_tools()
    repo.configure("echo bad style; exit 1")
    repo.write("a.md", "a\n")
    return repo


def test_sends_back_a_subagent_that_changed_code(failing_repo: TemporaryRepo) -> None:
    failing_repo.start_subagent()
    failing_repo.write("b.md", "b\n")
    result = failing_repo.finish_subagent()
    assert result.returncode == 2
    assert "bad style" in result.stderr


def test_ignores_problems_a_subagent_did_not_add(failing_repo: TemporaryRepo) -> None:
    failing_repo.start_subagent()
    assert_silent(failing_repo.finish_subagent())


def test_ignores_a_subagent_with_no_saved_start(failing_repo: TemporaryRepo) -> None:
    assert_silent(failing_repo.finish_subagent())
    assert_silent(failing_repo.finish_subagent())


def test_checks_committed_work_in_the_subagents_worktree(
    failing_repo: TemporaryRepo, tmp_path: Path
) -> None:
    failing_repo.configure("pwd; exit 1")
    failing_repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    failing_repo.path = tmp_path / "ticket"
    failing_repo.start_subagent()
    failing_repo.write("b.md", "b\n")
    failing_repo.commit()
    assert f"{failing_repo.path.resolve()}\n" in failing_repo.finish_subagent().stderr


def test_stops_a_stuck_subagent_and_keeps_its_work(failing_repo: TemporaryRepo) -> None:
    failing_repo.start_subagent()
    failing_repo.write("b.md", "b\n")
    active = (False, True, True)
    results = [failing_repo.finish_subagent(continuing=each) for each in active]
    assert [result.returncode for result in results] == [2, 2, 0]
    assert '"continue": false' in results[-1].stdout
    assert (failing_repo.path / "b.md").read_text() == "b\n"


def test_counts_the_attempts_of_each_agent_separately(
    failing_repo: TemporaryRepo,
) -> None:
    failing_repo.start_subagent("a")
    failing_repo.start_subagent("b")
    failing_repo.fail_twice()
    failing_repo.write("b.md", "b\n")
    for continuing in (False, True):
        assert failing_repo.finish_subagent("a", continuing).returncode == 2
        assert failing_repo.finish_subagent("b", continuing).returncode == 2
    assert failing_repo.finish(stop_hook_active=True).returncode == 0


def test_compares_each_subagent_with_its_own_start(failing_repo: TemporaryRepo) -> None:
    failing_repo.start_subagent("writer")
    failing_repo.write("b.md", "b\n")
    failing_repo.start_subagent("reviewer")
    assert_silent(failing_repo.finish_subagent("reviewer"))
    assert failing_repo.finish_subagent("writer").returncode == 2


def test_blocks_only_the_push_when_a_check_cannot_run(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.start_subagent()
    repo.write("a.py", "a = 1\n")
    push = repo.push("git push", agent_id="a")
    assert push.returncode == 2
    assert "basedpyright needs a .venv" in push.stderr
    result = repo.finish_subagent()
    assert result.returncode == 0
    assert "basedpyright needs a .venv" in read_notice(result)


def test_lets_a_subagent_finish_on_a_failing_test(repo: TemporaryRepo) -> None:
    repo.configure("echo red; exit 1")
    repo.start_subagent()
    repo.write("tests/a.md", "a\n")
    assert_silent(repo.finish_subagent())
    repo.commit()
    assert "red" in repo.finish_subagent().stderr


def test_still_checks_unfinished_work_after_a_resume(
    failing_repo: TemporaryRepo,
) -> None:
    failing_repo.start_subagent()
    failing_repo.write("b.md", "b\n")
    assert failing_repo.finish_subagent().returncode == 2
    failing_repo.start_subagent()
    assert failing_repo.finish_subagent().returncode == 2


def test_starts_afresh_when_a_finished_subagent_resumes(
    failing_repo: TemporaryRepo,
) -> None:
    failing_repo.start_subagent()
    assert_silent(failing_repo.finish_subagent())
    failing_repo.write("b.md", "b\n")
    failing_repo.start_subagent()
    assert_silent(failing_repo.finish_subagent())


def test_starts_afresh_after_work_that_passed(repo: TemporaryRepo) -> None:
    repo.start_subagent()
    repo.write("a.md", "a\n")
    assert_silent(repo.finish_subagent())
    repo.configure("echo bad style; exit 1")
    repo.write("b.md", "b\n")
    repo.start_subagent()
    assert_silent(repo.finish_subagent())


def test_saves_no_start_when_switched_off(failing_repo: TemporaryRepo) -> None:
    failing_repo.env["CODING_STANDARDS"] = "off"
    failing_repo.start_subagent()
    failing_repo.env["CODING_STANDARDS"] = "on"
    failing_repo.write("b.md", "b\n")
    assert_silent(failing_repo.finish_subagent())


def test_removes_old_agent_files(repo: TemporaryRepo) -> None:
    old = repo.path / ".git" / "coding-standards-start-old"
    old.touch()
    os.utime(old, (0, 0))
    repo.start_subagent("new")
    assert not old.exists()
    assert (repo.path / ".git" / "coding-standards-start-new").exists()


@pytest.mark.parametrize("event", ["Stop", "SubagentStop"])
def test_blocks_even_when_the_failure_looks_like_a_missing_script(
    failing_repo: TemporaryRepo, event: str
) -> None:
    failing_repo.configure("echo No such file; exit 1")
    failing_repo.start_subagent()
    failing_repo.write("b.md", "b\n")
    result = failing_repo.finish(hook_event_name=event, agent_id="a")
    decision = cast(dict[str, str], json.loads(result.stdout))
    assert decision["decision"] == "block"
    assert "No such file" in decision["reason"]


@pytest.mark.parametrize(
    "event, script",
    [("SubagentStart", "save-start.sh"), ("SubagentStop", "check-done.sh")],
)
def test_registers_the_subagent_hooks(event: str, script: str) -> None:
    config = cast(
        dict[str, dict[str, object]], json.loads((HOOKS / "hooks.json").read_text())
    )
    assert f"/hooks/{script}" in json.dumps(config["hooks"][event])


@pytest.mark.parametrize("ignored", ["", "/.claude/worktrees/\n"])
def test_ignores_work_in_other_agents_worktrees(
    failing_repo: TemporaryRepo, ignored: str
) -> None:
    failing_repo.write(".gitignore", ignored)
    failing_repo.start_subagent()
    folder = ".claude/worktrees/other"
    failing_repo.git("worktree", "add", "-q", "-b", "other", folder)
    assert_silent(failing_repo.finish_subagent())
    failing_repo.write("b.md", "b\n")
    assert failing_repo.finish_subagent().returncode == 2
