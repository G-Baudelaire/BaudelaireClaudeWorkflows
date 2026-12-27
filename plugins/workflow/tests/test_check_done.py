import json
from pathlib import Path
from typing import cast

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.samples import LONG, LONG_TS, NEW_TOKEN
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_saves_nothing_without_a_temporary_folder(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    _ = (tmp_path / "mktemp").write_text("#!/bin/sh\nexit 1\n")
    (tmp_path / "mktemp").chmod(0o755)
    repo.env["PATH"] = f"{tmp_path}:{repo.env['PATH']}"
    repo.configure("exit 1")
    repo.write("a.md", "a\n")
    assert repo.finish().returncode == 1
    assert not (repo.path / ".git" / "coding-standards-passed").exists()


def test_reports_a_missing_base_branch_without_blocking(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=trunk\n")
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "checks skipped" in read_notice(result)


def test_checks_nothing_when_switched_off(repo: TemporaryRepo) -> None:
    repo.env["CODING_STANDARDS"] = "off"
    repo.write("a.py", LONG)
    assert_silent(repo.finish())


def test_does_nothing_before_setup(repo: TemporaryRepo) -> None:
    repo.config.unlink()
    repo.write("a.py", LONG)
    assert_silent(repo.finish())


def test_does_nothing_outside_a_repo(repo: TemporaryRepo, tmp_path: Path) -> None:
    repo.path = tmp_path
    repo.write("a.py", LONG)
    assert_silent(repo.finish())


def test_a_worktree_uses_the_main_checkouts_config(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.configure("echo from main; exit 1")
    repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    repo.path = tmp_path / "ticket"
    repo.write("a.md", "a\n")
    assert "from main" in repo.finish().stderr


def test_checks_files_changed_outside_the_edit_tool(repo: TemporaryRepo) -> None:
    repo.write("a file.py", LONG)
    repo.write("i.ts", "console.log();\n")
    repo.write("[id].ts", LONG_TS)
    result = repo.finish()
    assert result.returncode == 2
    assert "a file.py:1:1: CFQ" in result.stderr
    assert "[id].ts:1:1: The function" in result.stderr


def test_runs_the_team_checks(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1", "true", 'echo "saw $changed"; exit 3')
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 2
    assert "bad style" in result.stderr
    assert "saw a.py" in result.stderr


def test_reports_missing_team_tools_without_blocking(repo: TemporaryRepo) -> None:
    repo.configure("no-such-tool")
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "no-such-tool could not run" in read_notice(result)


def test_runs_again_only_after_a_change(repo: TemporaryRepo, tmp_path: Path) -> None:
    log = tmp_path / "log"
    repo.configure(f"echo run >> {log}")
    assert_silent(repo.finish())
    assert not log.exists()
    for content in ("a = 1\n", "a = 1\n", "a = 2\n"):
        repo.write("a.py", content)
        assert_silent(repo.finish())
    assert log.read_text() == "run\nrun\n"


def test_does_not_run_again_after_a_commit(repo: TemporaryRepo, tmp_path: Path) -> None:
    log = tmp_path / "log"
    repo.configure(f"echo run >> {log}")
    repo.write("a.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.commit()
    assert_silent(repo.finish())
    assert log.read_text() == "run\n"


def test_runs_the_team_checks_once_failing_tests_are_committed(
    repo: TemporaryRepo,
) -> None:
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.commit()
    assert "red" in repo.finish().stderr


def test_allows_failing_tests_until_code_changes(repo: TemporaryRepo) -> None:
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.write("size.py", "a = 1\n")
    assert "red" in repo.finish().stderr


def test_leaves_the_index_alone(repo: TemporaryRepo) -> None:
    repo.write("a.md", "a\n")
    assert_silent(repo.finish())
    assert repo.list_untracked() == "?? a.md\n"


def test_pauses_without_progress(repo: TemporaryRepo) -> None:
    repo.configure("echo 5 failed; exit 1")
    repo.write("a.py", "a = 1\n")
    results = [repo.finish(stop_hook_active=active) for active in (False, True, True)]
    assert [result.returncode for result in results] == [2, 2, 0]
    paused = cast(dict[str, object], json.loads(results[-1].stdout))
    assert paused["continue"] is False


def test_counts_again_after_a_new_message(repo: TemporaryRepo) -> None:
    repo.write("a.py", LONG)
    for continuing in (False, True, False, True):
        assert repo.finish(stop_hook_active=continuing).returncode == 2
    paused = repo.finish(stop_hook_active=True).stdout
    assert "CFQ" in cast(dict[str, str], json.loads(paused))["stopReason"]


def test_lists_my_problems_before_the_teams(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1")
    repo.write("a.py", 'size: int = "big"\n')
    repo.write("a.ts", 'export const size: number = "big";\n')
    repo.write("a.yaml", NEW_TOKEN)
    errors = repo.finish().stderr
    mine, _, team = errors.partition("bad style")
    assert "a.py:1: " in mine
    assert "a.ts:1: " in mine
    assert "a.yaml: Remove this secret" in mine
    assert "a." not in team
