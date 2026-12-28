from pathlib import Path

import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo


@pytest.fixture
def ticket(repo: TemporaryRepo, tmp_path: Path) -> TemporaryRepo:
    ticket = repo.add_worktree(tmp_path / "ticket")
    ticket.delete("old.json")
    ticket.commit()
    return ticket


def test_refuses_committed_work_that_fails(
    repo: TemporaryRepo, ticket: TemporaryRepo
) -> None:
    repo.remove_tools()
    repo.configure("pwd; echo bad style; exit 1")
    result = repo.check_merge(ticket.path)
    assert result.returncode == 1
    assert "Do not merge" in result.stdout
    assert f"{ticket.path.resolve()}\nbad style" in result.stdout


def test_accepts_work_that_passed(repo: TemporaryRepo, ticket: TemporaryRepo) -> None:
    ticket.write("a.md", "a\n")
    ticket.commit()
    result = repo.check_merge(ticket.path)
    assert (result.returncode, result.stdout) == (0, "Finish checks: nothing failed\n")


def test_accepts_work_with_checks_that_could_not_run(
    repo: TemporaryRepo, ticket: TemporaryRepo
) -> None:
    repo.configure("no-such-tool")
    result = repo.check_merge(ticket.path)
    assert result.returncode == 0
    assert "no-such-tool could not run" in result.stdout


def test_refuses_uncommitted_work(repo: TemporaryRepo, ticket: TemporaryRepo) -> None:
    repo.configure("echo red; exit 1")
    ticket.write("tests/b.md", "b\n")
    result = repo.check_merge(ticket.path)
    assert result.returncode == 1
    assert "Commit or remove these first:\n?? tests/" in result.stdout


def test_refuses_a_folder_that_is_not_a_worktree(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    assert repo.check_merge(tmp_path / "missing").returncode == 1


def test_says_when_the_checks_are_off(
    repo: TemporaryRepo, ticket: TemporaryRepo
) -> None:
    repo.env["CODING_STANDARDS"] = "off"
    repo.configure("echo bad style; exit 1")
    result = repo.check_merge(ticket.path)
    assert result.returncode == 0
    assert "Finish checks: could not run" in result.stdout


def test_says_when_the_checks_are_not_set_up(
    repo: TemporaryRepo, ticket: TemporaryRepo
) -> None:
    repo.config.unlink()
    result = repo.check_merge(ticket.path)
    assert result.returncode == 0
    assert "Finish checks: could not run" in result.stdout


@pytest.mark.parametrize(
    "config, reason",
    [
        ("base=trunk\n", "No commit is shared with trunk"),
        ("base=main\nquick_checks='make lint\n", "Correct this mistake in the config"),
    ],
)
def test_says_when_the_config_cannot_be_used(
    repo: TemporaryRepo, ticket: TemporaryRepo, config: str, reason: str
) -> None:
    _ = repo.config.write_text(config)
    result = repo.check_merge(ticket.path)
    assert result.returncode == 0
    assert result.stdout.startswith("Finish checks: could not run\n")
    assert reason in result.stdout


def test_refuses_failing_work_without_a_base_branch(
    repo: TemporaryRepo, ticket: TemporaryRepo
) -> None:
    _ = repo.config.write_text("base=trunk\nquick_checks='echo bad style; exit 1'\n")
    result = repo.check_merge(ticket.path)
    assert result.returncode == 1
    assert "bad style" in result.stdout


def test_checks_work_that_only_deletes_files(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.configure("echo bad style; exit 1")
    ticket = repo.add_worktree(tmp_path / "ticket")
    ticket.delete("old.json")
    ticket.commit()
    assert repo.check_merge(ticket.path).returncode == 1


def test_reuses_the_result_of_work_that_passed(
    repo: TemporaryRepo, ticket: TemporaryRepo, tmp_path: Path
) -> None:
    repo.configure(f"echo ran >> {tmp_path}/runs")
    for _ in range(2):
        assert repo.check_merge(ticket.path).returncode == 0
    assert (tmp_path / "runs").read_text() == "ran\n"
