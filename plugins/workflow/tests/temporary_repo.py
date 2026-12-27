import json
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path
from subprocess import CompletedProcess
from typing import TypedDict, cast

GIT_FOLDER = subprocess.check_output(["git", "--exec-path"], text=True).strip()
HOOKS = Path(__file__).parents[1] / "hooks"
SETUP = HOOKS.parent / "skills" / "setup"


class Settings(TypedDict):
    model: str
    permissions: dict[str, list[str]]
    attribution: dict[str, str]


class TemporaryRepo:
    def __init__(self, path: Path, plugin_data: Path) -> None:
        self.path: Path = path
        self.config: Path = path / ".claude.local" / "checks.sh"
        self.vectors: Path = path / ".claude.local" / "functions.db"
        self.settings: Path = path / ".claude" / "settings.local.json"
        self.env: dict[str, str] = create_environment(plugin_data)

    def configure(self, *quick_checks: str, team_pipeline: str = "") -> None:
        lines = "\n".join(quick_checks)
        commands = f"quick_checks='{lines}'\nteam_pipeline='{team_pipeline}'"
        _ = self.config.write_text(f"base=main\n{commands}\n")

    def configure_install(self, command: str) -> None:
        _ = self.config.write_text(f"base=main\ninstall_command='{command}'\n")

    def configure_old_name(self, setting: str = "checks='true'") -> None:
        _ = self.config.write_text(f"base=main\n{setting}\n")

    def remove_tools(self) -> None:
        self.env["CLAUDE_PLUGIN_DATA"] = str(self.path / "missing")

    def replace_program(self, name: str, folder: Path) -> None:
        _ = (folder / name).write_text("#!/bin/sh\nexit 1\n")
        (folder / name).chmod(0o755)
        self.env["PATH"] = f"{folder}:{self.env['PATH']}"

    def finish(self, **details: object) -> CompletedProcess[str]:
        return self.send("check-done.sh", details)

    def start_subagent(self, agent: str = "a") -> None:
        event = {"hook_event_name": "SubagentStart", "agent_id": agent}
        assert self.send("save-start.sh", event).returncode == 0

    def finish_subagent(
        self, agent: str = "a", continuing: bool = False
    ) -> CompletedProcess[str]:
        event = {"hook_event_name": "SubagentStop", "agent_id": agent}
        return self.finish(**event, stop_hook_active=continuing)

    def fail_twice(self) -> None:
        self.remove_tools()
        self.configure("echo bad style; exit 1")
        self.delete("old.json")
        for continuing in (False, True):
            assert self.finish(stop_hook_active=continuing).returncode == 2

    def start(self, event: str) -> CompletedProcess[str]:
        return self.send("load-rules.sh", {"hook_event_name": event})

    def push(self, command: str, **agent: str) -> CompletedProcess[str]:
        details = {"tool_name": "Bash", "tool_input": {"command": command}}
        event = {"hook_event_name": "PreToolUse", **details, **agent}
        return self.send("check-push.sh", event)

    def read_push(self, command: str) -> CompletedProcess[str]:
        names = ["common", "push-target"]
        load = "\n".join(f'. "{HOOKS}/{name}.sh"' for name in names)
        find = "find_pushes || { echo ignored; exit; }"
        step = f"read_event\n{find}\nenter_repo; reject_unseen_commits; echo checked"
        event = {"cwd": str(self.path), "tool_input": {"command": command}}
        script = f"hooks={HOOKS}\n{load}\n{step}"
        return self.run("sh", "-c", script, stdin=json.dumps(event))

    def send(self, script: str, details: Mapping[str, object]) -> CompletedProcess[str]:
        event = json.dumps({"cwd": str(self.path), **details})
        return self.run("sh", HOOKS / script, stdin=event)

    def review(self, *since: str) -> CompletedProcess[str]:
        return self.report("check-review.sh", *since)

    def check_merge(self, worktree: Path) -> CompletedProcess[str]:
        return self.report("check-merge.sh", str(worktree))

    def find_similar(self) -> CompletedProcess[str]:
        return self.report("find-similar.sh")

    def report(self, script: str, *arguments: str) -> CompletedProcess[str]:
        data = self.env["CLAUDE_PLUGIN_DATA"]
        return self.run("sh", HOOKS / script, data, *arguments)

    def may_retry(self, failures: int, continuing: bool) -> bool:
        arguments = [str(failures), str(continuing).lower()]
        return self.run("sh", HOOKS / "may-retry.sh", *arguments).returncode == 0

    def lint(self, file: str, *files: str) -> CompletedProcess[str]:
        return self.run(HOOKS / "new-problems.sh", "main", file, *files)

    def check_types(self, file: str, *files: str) -> CompletedProcess[str]:
        return self.check("new-type-problems.sh", file, *files)

    def check_typescript(self, file: str, *files: str) -> CompletedProcess[str]:
        return self.run(
            HOOKS / "new-typescript-problems.sh",
            "origin/main",
            "/dev/stderr",
            file,
            *files,
        )

    def check_security(self, file: str, *files: str) -> CompletedProcess[str]:
        return self.check("new-security-problems.sh", file, *files)

    def check_rust(self, workspace: str) -> CompletedProcess[str]:
        return self.check("new-rust-problems.sh", workspace)

    def check(self, script: str, *names: str) -> CompletedProcess[str]:
        return self.run(HOOKS / script, "origin/main", *names)

    def list_changed(self) -> str:
        return self.run_step('printf "%s" "$changed"').stdout

    def list_silenced(self) -> str:
        return self.run_step("list_silenced").stdout

    def run_quick_checks(self) -> CompletedProcess[str]:
        show = 'touch "$work/skipped" "$work/failed"; cat "$work/skipped"; cat "$work/failed" >&2'
        return self.run_step(f"run_quick_checks; {show}")

    def save_unless_passed(self) -> bool:
        step = "already_passed || { save_result; echo saved; }"
        return self.run_step(step).stdout == "saved\n"

    def run_step(self, step: str) -> CompletedProcess[str]:
        names = ["common", "changes", "saved-result", "team-checks", "agent-state"]
        load = "\n".join(f'. "{HOOKS}/{name}.sh"' for name in names)
        prepare = "load_config; enter_repo; find_changes; make_work_folder"
        return self.run("sh", "-c", f"{load}\n{prepare}\n{step}")

    def write_page(self) -> CompletedProcess[str]:
        return self.run("sh", SETUP / "write-page.sh")

    def write_settings(self) -> CompletedProcess[str]:
        return self.run("sh", SETUP / "write-settings.sh")

    def write_settings_over(self, old: Mapping[str, object]) -> Settings:
        self.write(".claude/settings.local.json", json.dumps(old))
        assert self.write_settings().returncode == 0
        return cast(Settings, json.loads(self.settings.read_text()))

    def try_checks(self) -> CompletedProcess[str]:
        return self.run("sh", SETUP / "try-checks.sh")

    def run(self, *command: str | Path, stdin: str = "") -> CompletedProcess[str]:
        return subprocess.run(
            command,
            check=False,
            input=stdin,
            cwd=self.path,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def write(self, name: str, content: str) -> None:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(content)

    def delete(self, name: str) -> None:
        (self.path / name).unlink()

    def link_packages(self, folder: Path) -> None:
        self.write(".gitignore", "ignored.py\n.venv\nnode_modules\n")
        (self.path / "node_modules").mkdir()
        (self.path / ".venv").symlink_to(folder)

    def start_branch(self) -> None:
        self.git("init", "-q", "--template=", "-b", "main")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("checkout", "-q", "-b", "feature")
        self.write(".git/info/exclude", "/.claude.local/\n")
        self.write(".claude.local/checks.sh", "base=main\n")

    def add_worktree(self, path: Path) -> "TemporaryRepo":
        self.git("worktree", "add", "-q", "-b", path.name, str(path))
        return TemporaryRepo(path, Path(self.env["CLAUDE_PLUGIN_DATA"]))

    def add_to_main(self, name: str, content: str) -> None:
        self.write(name, content)
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def commit(self) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.git("add", "-A")
        self.git(*identity, "commit", "-q", "-m", "change")

    def git(self, *arguments: str) -> None:
        _ = subprocess.run([f"{GIT_FOLDER}/git", *arguments], cwd=self.path, check=True)

    def find_commit(self, name: str) -> str:
        command = [f"{GIT_FOLDER}/git", "rev-parse", name]
        return subprocess.check_output(command, cwd=self.path, text=True).strip()

    def count_worktrees(self) -> int:
        command = [f"{GIT_FOLDER}/git", "worktree", "list"]
        listed = subprocess.check_output(command, cwd=self.path, text=True)
        return len(listed.splitlines())

    def list_untracked(self) -> str:
        command = [f"{GIT_FOLDER}/git", "status", "--short"]
        return subprocess.check_output(command, cwd=self.path, text=True)


def create_environment(plugin_data: Path) -> dict[str, str]:
    inherited = {key: os.environ[key] for key in os.environ if key != "changed"}
    return {
        **inherited,
        "CLAUDE_PLUGIN_DATA": str(plugin_data),
        "CODING_STANDARDS": "on",
        "NODE_COMPILE_CACHE": str(plugin_data / "node"),
        "PATH": f"{GIT_FOLDER}:{os.environ['PATH']}",
    }
