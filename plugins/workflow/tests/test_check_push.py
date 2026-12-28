import json
from pathlib import Path
from typing import cast

import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.samples import LONG, NEW_TOKEN, OLD_SETTINGS
from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo


def test_runs_the_team_pipeline(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline='echo "full $changed"; exit 1')
    repo.write("a.md", "a\n")
    repo.commit()
    result = repo.push("git push -u origin feature")
    assert result.returncode == 2
    assert "full a.md" in result.stderr
    assert "quick" not in result.stderr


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
    repo.commit()
    result = repo.push("git push")
    assert result.returncode == 2
    assert "a.py:1:1: CFQ001" in result.stderr


def test_leaves_the_count_of_attempts_alone(repo: TemporaryRepo) -> None:
    repo.fail_twice()
    repo.commit()
    assert "bad style" in repo.push("git push").stderr
    assert repo.finish(stop_hook_active=True).returncode == 0


def test_runs_the_quick_checks_without_a_team_pipeline(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline="\n")
    repo.delete("old.json")
    repo.commit()
    result = repo.push("git push")
    assert result.returncode == 2
    assert "quick" in result.stderr


def test_repeats_nothing_that_passed_at_finish(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    log = tmp_path / "log"
    repo.configure(f"echo quick >> {log}")
    repo.delete("old.json")
    assert_silent(repo.finish())
    repo.commit()
    assert_silent(repo.push("git push"))
    assert log.read_text() == "quick\n"


def test_does_not_count_as_passing_the_finish_checks(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1", team_pipeline="true")
    repo.delete("old.json")
    repo.commit()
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
    repo.commit()
    result = repo.push("git push")
    assert result.returncode == 2
    assert "basedpyright needs a .venv" in result.stderr


def test_gives_only_a_notice_at_finish_for_the_same_check(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", "a = 1\n")
    repo.commit()
    assert repo.finish().returncode == 0
    assert repo.push("git push").returncode == 2
    result = repo.finish()
    assert result.returncode == 0
    assert "basedpyright needs a .venv" in read_notice(result)


def test_allows_files_the_team_leaves_out_of_typescript(repo: TemporaryRepo) -> None:
    repo.write("tsconfig.json", '{\n  "files": [\n    "index.ts"\n  ]\n}\n')
    repo.write("index.ts", "console.log();\n")
    repo.write("a.config.ts", "console.log();\n")
    assert "TypeScript skipped a.config.ts" in read_notice(repo.finish())
    repo.commit()
    assert_silent(repo.push("git push"))


def test_is_blocked_without_a_branch_point(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("base=trunk\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "could not run. No commit is shared with trunk" in result.stderr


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
    worktree.commit()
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


def test_refuses_a_fix_that_is_not_committed(repo: TemporaryRepo) -> None:
    repo.write("a.py", LONG)
    repo.commit()
    repo.write("a.py", "a = 1\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "Commit them, then push again" in result.stderr
    assert " M a.py" in result.stderr


def test_refuses_a_new_file_that_is_not_committed(repo: TemporaryRepo) -> None:
    repo.configure(team_pipeline="test -f needed.md")
    repo.write("needed.md", "a\n")
    result = repo.push("git push")
    assert result.returncode == 2
    assert "?? needed.md" in result.stderr


def test_ignores_work_in_other_agents_worktrees(repo: TemporaryRepo) -> None:
    other = repo.add_worktree(repo.path / ".claude" / "worktrees" / "other")
    other.write("a.py", LONG)
    assert_silent(repo.push("git push"))


@pytest.mark.parametrize("program", ["jq", "node"])
def test_is_blocked_when_the_command_cannot_be_read(
    repo: TemporaryRepo, tmp_path: Path, program: str
) -> None:
    repo.replace_program(program, tmp_path)
    result = repo.push("git push")
    assert result.returncode == 2
    assert f"Get `{program} --version` to work" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "git add a\ngit push",
        "cd web && /usr/bin/git push origin",
        'git --no-pager -C "/a b" -c user.name=t push',
    ],
)
def test_is_blocked_when_a_longer_push_cannot_be_read(
    repo: TemporaryRepo, tmp_path: Path, command: str
) -> None:
    repo.replace_program("node", tmp_path)
    assert "Get `node --version` to work" in repo.push(command).stderr


@pytest.mark.parametrize("program", ["jq", "node"])
@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git stash push -m wip",
        "git --no-pager stash push",
        "echo push",
        "docker push x/y",
        'git commit -m "add the push hook"',
    ],
)
def test_leaves_other_commands_alone_when_nothing_can_be_read(
    repo: TemporaryRepo, tmp_path: Path, program: str, command: str
) -> None:
    repo.replace_program(program, tmp_path)
    assert_silent(repo.push(command))


def test_looks_only_at_the_command_when_nothing_can_be_read(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.replace_program("jq", tmp_path)
    details = {"command": "ls", "description": "Look before git push"}
    event = {"hook_event_name": "PreToolUse", "tool_input": details}
    assert_silent(repo.send("check-push.sh", event))


def test_ignores_the_name_of_the_folder_when_nothing_can_be_read(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.write("git push/a.md", "a\n")
    repo.replace_program("jq", tmp_path)
    event = {"cwd": f"{repo.path}/git push", "tool_input": {"command": "ls"}}
    assert_silent(repo.send("check-push.sh", event))


def test_leaves_other_repos_alone_when_nothing_can_be_read(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.config.unlink()
    repo.replace_program("jq", tmp_path)
    assert_silent(repo.push("git push"))


def test_runs_the_quick_checks_when_files_are_only_deleted(repo: TemporaryRepo) -> None:
    repo.configure("echo quick; exit 1")
    repo.delete("old.json")
    repo.commit()
    assert "quick" in repo.push("git push").stderr


def test_sees_every_shell_command() -> None:
    config = cast(
        dict[str, dict[str, list[object]]],
        json.loads((HOOKS / "hooks.json").read_text()),
    )
    assert "/hooks/check-push.sh" in json.dumps(config["hooks"]["PreToolUse"])
    assert '"if"' not in json.dumps(config["hooks"]["PreToolUse"])


@pytest.mark.parametrize(
    "command",
    [
        "git push origin --delete old",
        "git commit -m \"$(cat <<'EOF'\nSay when\ngit push\nis safe\nEOF\n)\"",
    ],
)
def test_ignores_commands_that_send_no_code(repo: TemporaryRepo, command: str) -> None:
    repo.configure(team_pipeline="exit 1")
    repo.write("a.md", "a\n")
    assert_silent(repo.push(command))


def test_is_blocked_for_another_checkout(repo: TemporaryRepo, tmp_path: Path) -> None:
    _ = repo.add_worktree(tmp_path / "ticket")
    result = repo.push("git -C ../ticket push")
    assert result.returncode == 2
    assert "in a separate command first" in result.stderr
