import json
from pathlib import Path
from typing import cast

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.samples import (
    CALL,
    LONG,
    LONG_TS,
    NEW_TOKEN,
    OLD,
    OLD_SETTINGS,
    OLD_TOKEN,
    UNTYPED,
)
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_saves_nothing_without_a_temporary_folder(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.replace_program("mktemp", tmp_path)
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


def test_checks_files_changed_outside_the_edit_tool(repo: TemporaryRepo) -> None:
    repo.write("a file.py", LONG)
    repo.write("i.ts", "console.log();\n")
    repo.write("[id].ts", LONG_TS)
    result = repo.finish()
    assert result.returncode == 2
    assert "a file.py:1:1: CFQ" in result.stderr
    assert "[id].ts:1:1: The function" in result.stderr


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


def test_exempts_old_problems_in_changed_files(repo: TemporaryRepo) -> None:
    wrong = 'export const size: number = "big";\n'
    repo.add_to_main("old.ts", wrong)
    repo.write("old.ts", wrong + "console.log(size);\n")
    repo.write("old.py", OLD + CALL)
    repo.write("untyped.py", UNTYPED.format(name="old") + "print(1)\n")
    repo.write("old.env", OLD_TOKEN + "\nb=1\n")
    assert_silent(repo.finish())


def test_checks_types_even_when_the_team_runs_basedpyright(repo: TemporaryRepo) -> None:
    repo.configure("true basedpyright")
    repo.write("a.py", UNTYPED.format(name="fresh"))
    assert 'a.py:3: Type of "fresh" is Any (reportAny)' in repo.finish().stderr


def test_runs_the_team_checks_once_failing_tests_are_committed(
    repo: TemporaryRepo,
) -> None:
    repo.configure("echo red; exit 1")
    repo.write("tests/a.md", "a\n")
    assert_silent(repo.finish())
    repo.commit()
    assert "red" in repo.finish().stderr


def test_runs_again_only_after_a_change(repo: TemporaryRepo, tmp_path: Path) -> None:
    log = tmp_path / "log"
    repo.configure(f"echo run >> {log}")
    assert_silent(repo.finish())
    assert not log.exists()
    repo.delete("old.json")
    assert_silent(repo.finish())
    assert_silent(repo.finish())
    assert log.read_text() == "run\n"


def test_runs_again_after_skipping_a_check(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.ts", "console.log();\n")
    for _ in range(2):
        result = repo.finish()
        assert result.returncode == 0
        assert "TypeScript could not run" in read_notice(result)


def test_lists_new_suppressions_once_without_blocking(repo: TemporaryRepo) -> None:
    repo.write("a.rs", "#![allow(dead_code)]\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "a.rs: #![allow(dead_code)]" in read_notice(result)
    assert_silent(repo.finish())


def test_pauses_without_progress(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.configure("echo 5 failed; exit 1")
    repo.delete("old.json")
    active = (False, True, False, True, True)
    results = [repo.finish(stop_hook_active=each) for each in active]
    assert [result.returncode for result in results] == [2, 2, 2, 2, 0]
    paused = cast(dict[str, object], json.loads(results[-1].stdout))
    assert paused["continue"] is False
    assert "5 failed" in str(paused["stopReason"])


@pytest.mark.parametrize("setting", OLD_SETTINGS)
def test_gives_a_notice_every_time_about_an_old_name(
    repo: TemporaryRepo, setting: str
) -> None:
    repo.configure_old_name(setting)
    repo.delete("old.json")
    assert repo.save_unless_passed()
    for _ in range(2):
        result = repo.finish()
        assert result.returncode == 0
        assert "run /workflow:setup" in read_notice(result)


def test_mentions_an_old_name_when_checks_fail(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.configure_old_name("quick_checks='echo bad style; exit 1'\nchecks=''")
    repo.delete("old.json")
    results = [repo.finish(stop_hook_active=each) for each in (False, True, True)]
    assert [result.returncode for result in results] == [2, 2, 0]
    assert "run /workflow:setup" in results[0].stderr
    assert "run /workflow:setup" in results[-1].stdout


def test_runs_the_quick_checks_when_files_are_only_deleted(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1")
    repo.delete("old.json")
    assert "bad style" in repo.finish().stderr
    repo.commit()
    assert "bad style" in repo.finish().stderr


def test_skips_commands_for_changed_files_when_there_are_none(
    repo: TemporaryRepo,
) -> None:
    repo.configure(
        "echo checks everything $changed; exit 1", "echo b ${changed}; exit 1"
    )
    repo.delete("old.json")
    assert_silent(repo.finish())


@pytest.mark.parametrize(
    "config, reason",
    [
        ("base=trunk\n", "No commit is shared with trunk"),
        ("base=main\nquick_checks='make lint\n", "Correct this mistake in the config"),
    ],
)
def test_gives_a_notice_when_the_config_cannot_be_used(
    repo: TemporaryRepo, config: str, reason: str
) -> None:
    _ = repo.config.write_text(config)
    result = repo.finish()
    assert result.returncode == 0
    assert reason in read_notice(result)


def test_still_runs_the_quick_checks_without_a_base_branch(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=trunk\nquick_checks='echo bad style; exit 1'\n")
    repo.write("a.md", "a\n")
    assert "bad style" in repo.finish().stderr


def test_counts_the_attempts_of_each_session_separately(repo: TemporaryRepo) -> None:
    repo.configure("echo bad style; exit 1")
    repo.delete("old.json")
    results = [
        repo.finish(session_id=session, stop_hook_active=active).returncode
        for active in (False, True)
        for session in ("one", "two")
    ]
    assert results == [2, 2, 2, 2]
