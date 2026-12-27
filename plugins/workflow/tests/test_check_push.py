from pathlib import Path

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.samples import LONG, NEW_TOKEN, OLD_SETTINGS
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_runs_the_team_pipeline(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline="echo full; exit 1")
    repo.write("a.md", "a\n")
    result = repo.push("git push -u origin feature")
    assert result.returncode == 2
    assert "full" in result.stderr
    assert "quick" not in result.stderr


@pytest.mark.parametrize(
    "command",
    ["git push", "cd web && git -C . push --force", "CI=1 git push 2>&1 | tail"],
)
def test_checks_a_push(repo: TemporaryRepo, command: str) -> None:
    repo.configure(team_pipeline="echo full; exit 1")
    result = repo.push(command)
    assert result.returncode == 2
    assert "full" in result.stderr


@pytest.mark.parametrize(
    "command",
    ["git stash push", "git log $(date)", 'git commit -m "check before git push"'],
)
def test_ignores_other_commands(repo: TemporaryRepo, command: str) -> None:
    repo.configure(team_pipeline="exit 1")
    assert_silent(repo.push(command))


def test_reports_secrets_removed_in_a_later_commit(repo: TemporaryRepo) -> None:
    repo.write("a file.yaml", NEW_TOKEN)
    repo.commit()
    repo.write("a file.yaml", "a=1\n")
    repo.commit()
    result = repo.push("git push")
    assert result.returncode == 2
    assert "a file.yaml: Remove this secret from commit" in result.stderr
    assert "old.env" not in result.stderr
    assert NEW_TOKEN not in result.stderr


def test_runs_the_finish_checks(repo: TemporaryRepo) -> None:
    repo.write("a.py", LONG)
    result = repo.push("git push")
    assert result.returncode == 2
    assert "a.py:1:1: CFQ001" in result.stderr


def test_leaves_the_count_of_attempts_alone(repo: TemporaryRepo) -> None:
    repo.fail_twice()
    assert "bad style" in repo.push("git push").stderr
    assert repo.finish(stop_hook_active=True).returncode == 0


def test_must_be_separate_from_the_commit(repo: TemporaryRepo) -> None:
    result = repo.push("git add -A && git commit -m x && git push")
    assert result.returncode == 2
    assert "separate command" in result.stderr


def test_runs_the_quick_checks_without_a_team_pipeline(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline="\n")
    repo.write("a.md", "a\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "quick" in result.stderr


def test_runs_the_quick_checks_when_only_tests_are_uncommitted(
    repo: TemporaryRepo,
) -> None:
    repo.configure("echo quick; exit 1")
    repo.write("tests/a.md", "a\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "quick" in result.stderr


def test_repeats_nothing_that_passed_at_finish(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    log = tmp_path / "log"
    repo.configure(f"echo quick >> {log}")
    repo.write("a.md", "a\n")
    assert_silent(repo.finish())
    assert_silent(repo.push("git push"))
    assert log.read_text() == "quick\n"


def test_does_not_count_as_passing_the_finish_checks(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline="true")
    repo.write("a.md", "a\n")
    assert_silent(repo.push("git push"))
    assert "quick" in repo.finish().stderr


def test_is_blocked_when_a_team_command_cannot_run(repo: TemporaryRepo) -> None:
    repo.configure(team_pipeline="no-such-tool --all")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "no-such-tool --all could not run: " in result.stderr
    assert "not found" in result.stderr


def test_is_blocked_when_the_secret_scanner_is_missing(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    result = repo.push("git push")
    assert result.returncode == 2
    assert "gitleaks could not run: " in result.stderr
    assert "No such file" in result.stderr


def test_is_blocked_when_types_cannot_be_checked(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", "a = 1\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "basedpyright needs a .venv" in result.stderr


def test_gives_only_a_notice_at_finish_for_the_same_check(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", "a = 1\n")
    for _ in range(2):
        assert repo.push("git push").returncode == 2
        result = repo.finish()
        assert result.returncode == 0
        assert "basedpyright needs a .venv" in read_notice(result)


def test_allows_files_the_team_leaves_out_of_typescript(repo: TemporaryRepo) -> None:
    repo.write("tsconfig.json", '{\n  "files": [\n    "index.ts"\n  ]\n}\n')
    repo.write("index.ts", "console.log();\n")
    repo.write("a.config.ts", "console.log();\n")
    assert "TypeScript skipped a.config.ts" in read_notice(repo.finish())
    assert_silent(repo.push("git push"))


def test_is_blocked_without_a_branch_point(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=trunk\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "could not run: no commit is shared with trunk" in result.stderr


def test_is_blocked_by_a_broken_config(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=main\nteam_pipeline='make ci\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "checks.sh" in result.stderr


def test_is_blocked_without_a_temporary_folder(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.replace_program("mktemp", tmp_path)
    result = repo.push("git push")
    assert result.returncode == 2
    assert "could not run: no temporary folder" in result.stderr


def test_checks_a_worktree(repo: TemporaryRepo, tmp_path: Path) -> None:
    repo.configure(team_pipeline="basename $PWD; exit 1")
    worktree = repo.add_worktree(tmp_path / "ticket")
    worktree.write("a.yaml", NEW_TOKEN)
    worktree.commit()
    worktree.write("a.yaml", "a=1\n")
    worktree.commit()
    result = worktree.push("git push", agent_id="a1", agent_type="general-purpose")
    assert result.returncode == 2
    assert "a.yaml: Remove this secret from commit" in result.stderr
    assert "failed:\nticket" in result.stderr


def test_runs_the_finish_checks_in_a_worktree(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    worktree = repo.add_worktree(tmp_path / "ticket")
    worktree.write("a.py", LONG)
    result = worktree.push("git push", agent_id="a1", agent_type="general-purpose")
    assert result.returncode == 2
    assert "a.py:1:1: CFQ001" in result.stderr
    assert "basedpyright needs a .venv" in result.stderr


@pytest.mark.parametrize("setting", OLD_SETTINGS)
def test_is_blocked_by_an_old_name(repo: TemporaryRepo, setting: str) -> None:
    repo.configure_old_name(setting)
    result = repo.push("git push")
    assert result.returncode == 2
    assert "run /workflow:setup" in result.stderr


@pytest.mark.parametrize("name", ["checks", "team_pipeline"])
def test_ignores_settings_outside_the_config(repo: TemporaryRepo, name: str) -> None:
    repo.env[name] = "exit 1"
    assert_silent(repo.push("git push"))
