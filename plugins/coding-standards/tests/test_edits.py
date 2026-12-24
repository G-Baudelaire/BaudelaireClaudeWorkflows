import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).parents[1] / "hooks"
sys.path.insert(0, str(HOOKS))

from tools import install_tools

LANGUAGES = ("python", "rust", "typescript", "json")
CALL = "    a()\n"
LONG_PYTHON = "def run():\n" + CALL * 11
NESTED_PYTHON = "def run():\n if a:\n  for x in y:\n   while b:\n    c()\n"
LONG_TYPESCRIPT = "function run() {\n" + "  a();\n" * 11 + "}\n"
NESTED_TYPESCRIPT = "if (a) { if (b) { if (c) { d(); } } }\n"
TEAM_LINT = "sh -c '! grep -Hn forbidden \"$@\"' lint {files}"


@pytest.mark.parametrize(
    "name, content, expected",
    [
        ("a.py", LONG_PYTHON, "a.py:1 Function run has length 11"),
        ("a.py", NESTED_PYTHON, "a.py:2 Too many nested blocks"),
        ("a.py", "x = 1  # why\n", "a.py:1 Remove this comment: # why"),
        ("a.rs", "// why\nfn run() {}\n", "a.rs:1 Remove this comment: // why"),
        ("a.ts", LONG_TYPESCRIPT, "a.ts:1 The function `run` has too many lines"),
        ("a.ts", NESTED_TYPESCRIPT, "a.ts:1 Blocks are nested too deeply"),
        ("a.tsx", "// why\nrun();\n", "a.tsx:1 Remove this comment: // why"),
        ("a.json", '{"a": {"b": 1}}\n', "a.json:1 Put every key"),
    ],
)
def test_reports_each_rule(edit, name, content, expected):
    output = edit(name, content)
    assert output["decision"] == "block"
    assert expected in output["reason"]
    assert "systemMessage" not in output


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.py", "def run():\n" + CALL * 10),
        ("a.rs", "fn run() {}\n"),
        ("a.ts", "run();\n"),
        ("a.json", '{\n  "a": 1\n}\n'),
        ("a.md", "# heading\n"),
    ],
)
def test_accepts_clean_files(edit, name, content):
    assert edit(name, content) == {}


def test_exempts_problems_already_on_main(edit):
    assert edit("old.py", OLD_PYTHON.replace("size", "size, extra")) == {}
    assert edit("old.json", '{"a": {"b": 2}}\n') == {}


def test_reports_only_the_edited_file(repo, edit):
    (repo / "other.py").write_text(LONG_PYTHON)
    assert edit("a.py", "a = 1\n") == {}


def test_reports_syntax_errors(edit):
    assert "a.py:1" in edit("a.py", "def run(:\n")["reason"]
    assert "a.json" in edit("a.json", '{"a": \n')["reason"]
    assert "a.ts" in edit("a.ts", "function (\n")["reason"]


def test_ignores_files_outside_the_repo_or_projects(repo, tmp_path, edit):
    (tmp_path / "outside.py").write_text(LONG_PYTHON)
    assert run_edit(repo, tmp_path / "outside.py", {}) == {}
    write_config(repo, [{"path": "api", "language": "python"}])
    assert edit("a.py", LONG_PYTHON) == {}


def test_runs_the_team_linter_from_its_project_folder(repo, edit):
    write_config(repo, [{"path": "api", "language": "python", "lint": TEAM_LINT}])
    (repo / "api").mkdir()
    assert edit("api/a file.py", "x = 1\n") == {}
    reason = edit("api/a file.py", "forbidden = 1\n")["reason"]
    assert "a file.py:1:forbidden = 1" in reason


def test_reports_a_missing_team_linter_as_skipped(repo, edit):
    lint = "no-such-linter {files}"
    write_config(repo, [{"path": ".", "language": "python", "lint": lint}])
    output = edit("a.py", "x = 1\n")
    assert list(output) == ["systemMessage"]
    assert "no-such-linter" in output["systemMessage"]


def test_reports_missing_tools_as_skipped(repo, tmp_path):
    (repo / "a.py").write_text(LONG_PYTHON)
    output = run_edit(repo, repo / "a.py", {"CLAUDE_PLUGIN_DATA": str(tmp_path)})
    assert list(output) == ["systemMessage"]
    assert "flake8 is not installed" in output["systemMessage"]


OLD_PYTHON = "def run(size):\n" + CALL * 40


@pytest.fixture
def edit(repo, plugin_data):
    def write_and_check(name, content):
        (repo / name).write_text(content)
        return run_edit(repo, repo / name, {"CLAUDE_PLUGIN_DATA": str(plugin_data)})

    return write_and_check


@pytest.fixture(scope="session")
def plugin_data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("plugin")
    install_tools(folder / "tools")
    return folder


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    path.mkdir()
    (path / "old.py").write_text(OLD_PYTHON)
    (path / "old.json").write_text('{"a": {"b": 1}}\n')
    commit_as_main(path)
    write_config(path, [{"path": ".", "language": name} for name in LANGUAGES])
    return path


def commit_as_main(path):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    for args in (
        ["init", "-q", "-b", "main"],
        ["add", "-A"],
        [*identity, "commit", "-q", "-m", "first"],
        ["checkout", "-q", "-b", "feature"],
    ):
        subprocess.run(["git", *args], cwd=path, check=True)


def write_config(repo, projects):
    content = json.dumps({"base_branch": "main", "projects": projects})
    (repo / ".git" / "coding-standards.json").write_text(content)


def run_edit(repo, path, env):
    details = {"cwd": str(repo), "tool_input": {"file_path": str(path)}}
    event = json.dumps({"hook_event_name": "PostToolUse", **details})
    command = [sys.executable, HOOKS / "pipeline.py"]
    options = {"env": {**os.environ, **env}, "capture_output": True, "text": True}
    result = subprocess.run(command, input=event, check=True, **options)
    return json.loads(result.stdout or "{}")
