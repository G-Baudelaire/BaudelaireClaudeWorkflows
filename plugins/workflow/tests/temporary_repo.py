import json
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path
from subprocess import CompletedProcess
from typing import TypedDict, cast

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
        data = {"CLAUDE_PLUGIN_DATA": str(plugin_data), "CODING_STANDARDS": "on"}
        self.env: dict[str, str] = {**os.environ, **data}

    def configure(self, *checks: str, push_checks: str = "") -> None:
        lines = "\n".join(checks)
        settings = f"base=main\nchecks='{lines}'\npush_checks='{push_checks}'\n"
        _ = self.config.write_text(settings)

    def remove_tools(self) -> None:
        self.env["CLAUDE_PLUGIN_DATA"] = str(self.path / "missing")

    def finish(self, **details: object) -> CompletedProcess[str]:
        return self.send("check-done.sh", details)

    def start(self, event: str) -> CompletedProcess[str]:
        return self.send("load-rules.sh", {"hook_event_name": event})

    def push(self, command: str) -> CompletedProcess[str]:
        details = {"tool_name": "Bash", "tool_input": {"command": command}}
        event = {"hook_event_name": "PreToolUse", **details}
        return self.send("check-push.sh", event)

    def send(self, script: str, details: Mapping[str, object]) -> CompletedProcess[str]:
        event = json.dumps({"cwd": str(self.path), **details})
        return subprocess.run(
            ["sh", HOOKS / script],
            check=False,
            input=event,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def review(self, *since: str) -> CompletedProcess[str]:
        return self.report("check-review.sh", *since)

    def find_similar(self) -> CompletedProcess[str]:
        return self.report("find-similar.sh")

    def report(self, script: str, *arguments: str) -> CompletedProcess[str]:
        data = self.env["CLAUDE_PLUGIN_DATA"]
        return self.run("sh", HOOKS / script, data, *arguments)

    def may_retry(self, failures: int, continuing: bool) -> bool:
        arguments = [str(failures), str(continuing).lower()]
        return self.run("sh", HOOKS / "may-retry.sh", *arguments).returncode == 0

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

    def run(self, *command: str | Path) -> CompletedProcess[str]:
        return subprocess.run(
            command,
            check=False,
            cwd=self.path,
            env=self.env,
            capture_output=True,
            text=True,
        )

    def write(self, name: str, content: str) -> None:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_text(content)

    def link_packages(self, folder: Path) -> None:
        self.write(".gitignore", "ignored.py\n.venv\nnode_modules\n")
        (self.path / "node_modules").mkdir()
        (self.path / ".venv").symlink_to(folder)

    def start_branch(self) -> None:
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("checkout", "-q", "-b", "feature")
        self.write(".git/info/exclude", "/.claude.local/\n")
        self.write(".claude.local/checks.sh", "base=main\n")

    def add_to_main(self, name: str, content: str) -> None:
        self.write(name, content)
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def commit(self) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.git("add", "-A")
        self.git(*identity, "commit", "-q", "-m", "change")

    def git(self, *arguments: str) -> None:
        _ = subprocess.run(["git", *arguments], cwd=self.path, check=True)

    def find_commit(self, name: str) -> str:
        command = ["git", "rev-parse", name]
        return subprocess.check_output(command, cwd=self.path, text=True).strip()

    def list_untracked(self) -> str:
        command = ["git", "status", "--short"]
        return subprocess.check_output(command, cwd=self.path, text=True)
