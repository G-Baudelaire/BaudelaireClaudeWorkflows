from pathlib import Path

from plugins.workflow.tests.results import assert_silent
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_a_worktree_uses_the_main_checkouts_config(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.configure("echo from main; exit 1")
    repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    repo.path = tmp_path / "ticket"
    repo.write("a.md", "a\n")
    assert "from main" in repo.run_team_checks().stderr


def test_reports_every_failing_check(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1", "true", 'echo "saw $changed"; exit 3')
    repo.write("a.py", "a = 1\n")
    errors = repo.run_team_checks().stderr
    assert "bad style" in errors
    assert "saw a.py" in errors


def test_reports_missing_tools_without_blocking(repo: TemporaryRepo) -> None:
    repo.configure("no-such-tool")
    repo.write("a.py", "a = 1\n")
    result = repo.run_team_checks()
    assert result.stderr == ""
    assert "no-such-tool could not run" in result.stdout


def test_runs_once_failing_tests_are_committed(repo: TemporaryRepo) -> None:
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.run_team_checks())
    repo.commit()
    assert "red" in repo.run_team_checks().stderr


def test_allows_failing_tests_until_code_changes(repo: TemporaryRepo) -> None:
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.run_team_checks())
    repo.write("size.py", "a = 1\n")
    assert "red" in repo.run_team_checks().stderr
