from pathlib import Path

import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo


@pytest.fixture
def ticket(repo: TemporaryRepo, tmp_path: Path) -> Path:
    folder = tmp_path / "ticket"
    repo.git("worktree", "add", "-q", "-b", "ticket", str(folder))
    return folder


def commit_ticket(repo: TemporaryRepo, ticket: Path) -> None:
    checkout, repo.path = repo.path, ticket
    repo.write("a.md", "a\n")
    repo.commit()
    repo.path = checkout


def test_refuses_committed_work_that_fails(repo: TemporaryRepo, ticket: Path) -> None:
    repo.configure("pwd; echo bad style; exit 1")
    commit_ticket(repo, ticket)
    result = repo.check_merge(ticket)
    assert result.returncode == 1
    assert "Do not merge" in result.stdout
    assert f"{ticket.resolve()}\nbad style" in result.stdout


def test_accepts_work_that_passed(repo: TemporaryRepo, ticket: Path) -> None:
    commit_ticket(repo, ticket)
    result = repo.check_merge(ticket)
    assert (result.returncode, result.stdout) == (0, "Finish checks: nothing failed\n")


def test_accepts_work_with_checks_that_could_not_run(
    repo: TemporaryRepo, ticket: Path
) -> None:
    repo.configure("no-such-tool")
    commit_ticket(repo, ticket)
    result = repo.check_merge(ticket)
    assert result.returncode == 0
    assert "no-such-tool could not run" in result.stdout


def test_refuses_uncommitted_work(repo: TemporaryRepo, ticket: Path) -> None:
    repo.configure("echo red; exit 1")
    commit_ticket(repo, ticket)
    (ticket / "tests").mkdir()
    _ = (ticket / "tests" / "b.md").write_text("b\n")
    result = repo.check_merge(ticket)
    assert result.returncode == 1
    assert "Commit or remove these first:\n?? tests/" in result.stdout


def test_refuses_a_folder_that_is_not_a_worktree(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    assert repo.check_merge(tmp_path / "missing").returncode == 1


def test_says_when_the_checks_are_off(repo: TemporaryRepo, ticket: Path) -> None:
    repo.env["CODING_STANDARDS"] = "off"
    repo.configure("echo bad style; exit 1")
    commit_ticket(repo, ticket)
    result = repo.check_merge(ticket)
    assert result.returncode == 0
    assert "Finish checks: could not run" in result.stdout


def test_says_when_the_checks_are_not_set_up(repo: TemporaryRepo, ticket: Path) -> None:
    repo.config.unlink()
    commit_ticket(repo, ticket)
    result = repo.check_merge(ticket)
    assert result.returncode == 0
    assert "Finish checks: could not run" in result.stdout


def test_reuses_the_result_of_work_that_passed(
    repo: TemporaryRepo, ticket: Path, tmp_path: Path
) -> None:
    repo.configure(f"echo ran >> {tmp_path}/runs")
    commit_ticket(repo, ticket)
    for _ in range(2):
        assert repo.check_merge(ticket).returncode == 0
    assert (tmp_path / "runs").read_text() == "ran\n"
