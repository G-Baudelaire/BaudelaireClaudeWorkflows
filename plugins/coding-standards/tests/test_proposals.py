import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).parents[1] / "hooks"
EXISTING = "x = f()  # type: ignore[a]\ny = 1\n"


@pytest.mark.parametrize(
    "name, line",
    [
        ("a.py", "import os  # noqa: F401"),
        ("a.py", "x = f()  # type: ignore"),
        ("a.py", "# pylint: disable=all"),
        ("a.py", "# ruff: noqa"),
        ("a.py", "def f():  # pragma: no cover"),
        ("a.ts", "// eslint-disable-next-line no-console"),
        ("a.ts", "/* oxlint-disable */"),
        ("a.tsx", "// @ts-expect-error"),
        ("a.ts", "// biome-ignore lint: reason"),
        ("a.rs", "#[allow(dead_code)]"),
        ("a.rs", "#![allow(clippy::all)]"),
        ("a.rs", "#[cfg_attr(test, allow(unused))]"),
        ("a.rs", "#[expect(unused)]"),
    ],
)
def test_asks_before_adding_a_suppression(repo, name, line):
    decision = write(repo, name, f"{line}\n")
    assert decision["permissionDecision"] == "ask"
    assert name in decision["permissionDecisionReason"]


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.py", "# fmt: on\nallow = 1\n"),
        ("a.ts", "const allow = 1;\n"),
        ("a.rs", "#[derive(Debug)]\nstruct Allow;\n"),
        ("a.json", '{"note": "eslint-disable"}\n'),
        ("a.md", "Use `# noqa` sparingly.\n"),
    ],
)
def test_allows_ordinary_code(repo, name, content):
    assert write(repo, name, content) is None


def test_keeps_existing_suppressions(repo):
    assert write(repo, "old.py", "z = 0\n" + EXISTING) is None
    assert edit(repo, "y = 1", "y = 2") is None
    assert edit(repo, "x = f()", "x = g()") is None


def test_allows_removing_a_suppression(repo):
    assert edit(repo, "  # type: ignore[a]", "") is None


def test_asks_when_a_suppression_gets_broader(repo):
    decision = edit(repo, "ignore[a]", "ignore")
    assert decision["permissionDecisionReason"].endswith("# type: ignore")


def test_asks_when_a_suppression_is_repeated(repo):
    assert edit(repo, "y = 1", "y = f()  # type: ignore[a]")


def test_asks_when_replacing_every_match_adds_suppressions(repo):
    decision = edit(repo, "= ", "=  # noqa\\\n", replace_all=True)
    assert decision["permissionDecisionReason"].count("noqa") == 2


@pytest.mark.parametrize(
    "name, before, after",
    [
        ("ruff.toml", "", "x = 1\n"),
        ("web/eslint.config.mjs", "a\n", "b\n"),
        ("tsconfig.build.json", '{"strict": true}', '{"strict": false}'),
        ("pyproject.toml", "[tool.ruff.lint]\na = 1\n", "[tool.ruff.lint]\na = 2\n"),
        ("pyproject.toml", "[project]\n", "[project]\n[[tool.mypy.overrides]]\n"),
        ("pyproject.toml", "[tool.ruff]\na = [\n  1,\n]\n", "[tool.ruff]\na = [\n]\n"),
        ("Cargo.toml", "", "[lints.clippy]\nall = 'allow'\n"),
        ("setup.cfg", "", "[mypy]\nstrict = false\n"),
        ("package.json", "{}", '{"eslintConfig": {}}'),
    ],
)
def test_asks_before_changing_linter_settings(repo, name, before, after):
    (repo / name).parent.mkdir(exist_ok=True)
    (repo / name).write_text(before)
    decision = write(repo, name, after)
    assert decision["permissionDecision"] == "ask"
    assert f"linter settings in {name}" in decision["permissionDecisionReason"]


@pytest.mark.parametrize(
    "name, before, after",
    [
        (
            "pyproject.toml",
            "[tool.ruff]\na = 1\n",
            "[project]\nb = 1\n[tool.ruff]\na = 1\n",
        ),
        ("pyproject.toml", "[tool.pytest]\na = 1\n", "[tool.pytest]\na = 2\n"),
        ("Cargo.toml", "[dependencies]\n", "[dependencies]\nserde = '1'\n"),
        ("package.json", "{}", '{"dependencies": {"a": "1"}}'),
        ("other.toml", "", "[tool.ruff]\n"),
    ],
)
def test_allows_other_changes_to_shared_files(repo, name, before, after):
    (repo / name).write_text(before)
    assert write(repo, name, after) is None


def test_leaves_shell_commands_alone(repo):
    assert run_hook(repo, "Bash", {"command": "echo '# noqa'"}) is None


@pytest.fixture
def repo(tmp_path):
    path = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", path], check=True)
    languages = ("python", "rust", "typescript", "json")
    projects = [{"path": ".", "language": name} for name in languages]
    config = {"base_branch": "main", "projects": projects}
    (path / ".git" / "coding-standards.json").write_text(json.dumps(config))
    (path / "old.py").write_text(EXISTING)
    return path


def write(repo, name, content):
    tool_input = {"file_path": str(repo / name), "content": content}
    return run_hook(repo, "Write", tool_input)


def edit(repo, old, new, replace_all=False):
    strings = {"old_string": old, "new_string": new, "replace_all": replace_all}
    return run_hook(repo, "Edit", {"file_path": str(repo / "old.py"), **strings})


def run_hook(repo, tool, tool_input):
    details = {"cwd": str(repo), "tool_name": tool, "tool_input": tool_input}
    event = json.dumps({"hook_event_name": "PreToolUse", **details})
    command = [sys.executable, HOOKS / "pipeline.py"]
    options = {"capture_output": True, "text": True}
    result = subprocess.run(command, input=event, check=True, **options)
    return json.loads(result.stdout or "{}").get("hookSpecificOutput")
