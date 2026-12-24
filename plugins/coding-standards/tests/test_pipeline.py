import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).parents[1]
HOOKS = PLUGIN / "hooks"
sys.path.insert(0, str(HOOKS))

from config import ConfigError, load_config

VALID = {
    "base_branch": "main",
    "projects": [
        {"path": "api", "language": "python", "test": "uv run pytest {files}"},
        {"path": "web", "language": "typescript", "lint": "npx eslint {files}"},
        {"path": ".", "language": "json"},
    ],
    "push": ["make ci"],
}


EVENTS = ["SessionStart", "PreToolUse", "PostToolUse", "Stop"]


@pytest.mark.parametrize("event_name", EVENTS)
def test_does_nothing_outside_git(tmp_path, event_name):
    assert_silent(run_hook(tmp_path, event_name))


@pytest.mark.parametrize("event_name", EVENTS)
def test_does_nothing_without_setup(repo, event_name):
    assert_silent(run_hook(repo, event_name))


@pytest.mark.parametrize("event_name", EVENTS)
def test_accepts_valid_config(repo, event_name):
    write_config(repo, json.dumps(VALID))
    assert_silent(run_hook(repo, event_name))


@pytest.mark.parametrize("event_name", ["SessionStart", "Stop"])
def test_reports_broken_config_without_blocking(repo, event_name):
    write_config(repo, "{")
    result = run_hook(repo, event_name)
    output = json.loads(result.stdout)
    assert result.returncode == 0
    assert list(output) == ["systemMessage"]
    assert "coding-standards.json is invalid" in output["systemMessage"]


@pytest.mark.parametrize("event_name", ["PreToolUse", "PostToolUse"])
def test_stays_quiet_about_broken_config_on_edits(repo, event_name):
    write_config(repo, "{")
    assert_silent(run_hook(repo, event_name))


def test_finds_config_from_subfolder_and_worktree(repo, tmp_path):
    write_config(repo, "{")
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    commit = ["git", *identity, "commit", "-q", "--allow-empty", "-m", "first"]
    subprocess.run(commit, cwd=repo, check=True)
    worktree = tmp_path / "worktree"
    add = ["git", "worktree", "add", "-q", str(worktree)]
    subprocess.run(add, cwd=repo, check=True)
    (repo / "api").mkdir()
    assert "invalid" in run_hook(repo / "api", "Stop").stdout
    assert "invalid" in run_hook(worktree, "Stop").stdout


def test_loads_every_field(repo):
    config = load_config(write_config(repo, json.dumps(VALID)))
    assert config.base_branch == "main"
    assert config.push == ("make ci",)
    assert config.projects[0].test == "uv run pytest {files}"
    assert config.projects[1].lint == "npx eslint {files}"
    assert config.projects[2].language == "json"


@pytest.mark.parametrize(
    "change",
    [
        {"projects": [{"path": ".", "language": "cobol"}]},
        {"projects": [{"path": ".", "language": "rust", "tset": "x"}]},
        {"projects": None},
        {"unknown": 1},
    ],
)
def test_rejects_mistakes_in_config(repo, change):
    path = write_config(repo, json.dumps({**VALID, **change}))
    with pytest.raises(ConfigError):
        load_config(path)


def test_hook_definitions_point_at_the_script():
    definitions = json.loads((HOOKS / "hooks.json").read_text())["hooks"]
    assert sorted(definitions) == sorted(EVENTS)
    for groups in definitions.values():
        script = groups[0]["hooks"][0]["args"][0]
        assert Path(script.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN))).is_file()


def assert_silent(result):
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def run_hook(cwd, event_name):
    tool_input = {"file_path": str(cwd / "notes.txt"), "content": ""}
    details = {"cwd": str(cwd), "tool_name": "Write", "tool_input": tool_input}
    event = json.dumps({"hook_event_name": event_name, **details})
    command = [sys.executable, HOOKS / "pipeline.py"]
    return subprocess.run(
        command, input=event, capture_output=True, text=True, check=False
    )


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", path], check=True)
    return path


def write_config(repo, content):
    path = repo / ".git" / "coding-standards.json"
    path.write_text(content)
    return path
