from pathlib import Path

import pytest
from results import assert_silent, read_notice
from samples import LONG, NEW_TOKEN
from temporary_repo import TemporaryRepo


def test_runs_the_full_pipeline(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", push_checks="echo full; exit 1")
    result = repo.push("git push -u origin feature")
    assert result.returncode == 2
    assert "full" in result.stderr
    assert "quick" not in result.stderr


@pytest.mark.parametrize(
    "command",
    ["git push", "cd web && git -C . push --force", "CI=1 git push 2>&1 | tail"],
)
def test_checks_a_push(repo: TemporaryRepo, command: str) -> None:
    repo.configure(push_checks="exit 1")
    assert repo.push(command).returncode == 2


@pytest.mark.parametrize(
    "command",
    ["git stash push", "git log $(date)", 'git commit -m "check before git push"'],
)
def test_ignores_other_commands(repo: TemporaryRepo, command: str) -> None:
    repo.configure(push_checks="exit 1")
    assert_silent(repo.push(command))


def test_reports_secrets_removed_in_a_later_commit(repo: TemporaryRepo) -> None:
    repo.write("a file.yaml", NEW_TOKEN)
    repo.commit()
    repo.write("a file.yaml", "a=1\n")
    repo.commit()
    assert_silent(repo.finish())
    result = repo.push("git push")
    assert result.returncode == 2
    assert "a file.yaml: Remove this secret from commit" in result.stderr
    assert "old.env" not in result.stderr
    assert NEW_TOKEN not in result.stderr


def test_runs_the_finish_checks_without_using_up_attempts(repo: TemporaryRepo) -> None:
    repo.write("a.py", LONG)
    for _ in range(4):
        result = repo.push("git push")
        assert result.returncode == 2
        assert "a.py:1:1: CFQ001" in result.stderr


def test_must_be_separate_from_the_commit(repo: TemporaryRepo) -> None:
    result = repo.push("git add -A && git commit -m x && git push")
    assert result.returncode == 2
    assert "separate command" in result.stderr


def test_reports_missing_tools_without_blocking(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.configure(push_checks="no-such-tool")
    result = repo.push("git push")
    assert result.returncode == 0
    notice = read_notice(result)
    assert "gitleaks could not run" in notice
    assert "no-such-tool could not run" in notice
