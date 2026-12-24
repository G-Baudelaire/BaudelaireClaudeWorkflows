import json
import os
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).parents[1] / "hooks"
CALL = "    a()\n"
LONG = "def run():\n" + CALL * 11
OLD = "def old(size):\n" + CALL * 40
NESTED = "def run():\n if a:\n  for x in y:\n   while b:\n    c()\n"
LONG_TS = "function run() {\n" + "  a();\n" * 11 + "}\n"
NESTED_TS = "if (a) { if (b) { if (c) { d(); } } }\n"


@pytest.mark.parametrize(
    "name, content, expected",
    [
        ("a.py", LONG, "Function run has length"),
        ("a.py", NESTED, "Too many nested blocks"),
        ("a.py", "x = 1  # why\n", "Remove this comment: # why"),
        ("a.py", "def run(:\n", "a.py"),
        ("a.rs", "// why\nfn run() {}\n", "Remove this comment: // why"),
        ("a.ts", LONG_TS, "`run` has too many lines"),
        ("a.ts", NESTED_TS, "nested too deeply"),
        ("a.ts", "function (\n", "a.ts"),
        ("a folder/a.tsx", "// why\nrun();\n", "a folder/a.tsx: Remove this comment"),
        ("a.json", '{"a": {"b": 1}}\n', "a.json: Put every key"),
        ("old.py", OLD + "\n\n" + LONG, "Function run has length"),
    ],
)
def test_reports_new_problems(repo, name, content, expected):
    result = repo.edit(name, content)
    assert result.returncode == 2
    assert expected in result.stderr
    assert "Function old" not in result.stderr


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.py", "def run():\n" + CALL * 10),
        ("a.rs", "fn run() {}\n"),
        ("a.ts", "run();\n"),
        ("a.json", '{\n  "a": 1\n}\n'),
        ("a.md", "# heading\n"),
        ("ignored.py", LONG),
        ("old.py", "import a\n\n\n" + OLD.replace("size", "size, extra") + CALL),
        ("old.json", '{"a": {"b": 2}}\n'),
    ],
)
def test_accepts_clean_or_exempt_files(repo, name, content):
    assert_silent(repo.edit(name, content))


def test_ignores_files_outside_the_repo(repo, tmp_path):
    (tmp_path / "outside.py").write_text(LONG)
    assert_silent(repo.check(tmp_path / "outside.py"))


def test_reports_missing_tools_without_blocking(repo, tmp_path):
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    result = repo.edit("a.py", LONG)
    assert result.returncode == 0
    assert "ruff could not run" in json.loads(result.stdout)["systemMessage"]


def test_reports_a_missing_base_branch_without_blocking(repo):
    repo.config.write_text("base=trunk\n")
    result = repo.edit("a.py", LONG)
    assert result.returncode == 0
    assert "checks skipped" in json.loads(result.stdout)["systemMessage"]


@pytest.mark.parametrize(
    "name, old, new",
    [
        ("a.py", "x = f()", "x = f()  # type: ignore"),
        ("a.py", "# noqa: E501", "# noqa"),
        ("a.py", "y  # noqa", "y  # noqa\nz  # noqa"),
        ("a.ts", "", "// eslint-disable-next-line no-console"),
        ("a.rs", "", "#![allow(dead_code)]"),
        ("web/eslint.config.mjs", "a", "b"),
        ("tsconfig.build.json", "true", "false"),
    ],
)
def test_asks_before_suppressing(repo, name, old, new):
    assert repo.propose(name, "Edit", old_string=old, new_string=new) == "ask"


@pytest.mark.parametrize(
    "name, old, new",
    [
        ("a.py", "x = f()  # noqa", "x = g()  # noqa"),
        ("a.py", "x = f()  # noqa", "x = f()"),
        ("a.rs", "", "#[derive(Debug)]"),
        ("a.md", "", "Use `# noqa` sparingly."),
    ],
)
def test_allows_ordinary_edits(repo, name, old, new):
    assert repo.propose(name, "Edit", old_string=old, new_string=new) is None


def test_compares_a_rewrite_with_the_file_on_disk(repo):
    repo.write("a.py", "x = f()  # noqa\n")
    assert repo.propose("a.py", "Write", content="y = f()  # noqa\n") is None
    assert repo.propose("a.py", "Write", content="y  # noqa\nz  # noqa\n") == "ask"


@pytest.mark.parametrize("reason", ["switched off", "not set up", "not a repo"])
def test_does_nothing_when(repo, tmp_path, reason):
    if reason == "switched off":
        repo.env["CODING_STANDARDS"] = "off"
    if reason == "not set up":
        repo.config.unlink()
    if reason == "not a repo":
        repo.path = tmp_path
    assert_silent(repo.edit("a.py", LONG))
    assert repo.propose("a.py", "Write", content="x  # noqa\n") is None


def assert_silent(result):
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.fixture
def repo(tmp_path, plugin_data):
    repo = SampleRepo(tmp_path / "repo", plugin_data)
    repo.write("old.py", OLD)
    repo.write("old.json", '{"a": {"b": 1}}\n')
    repo.write(".gitignore", "ignored.py\n")
    repo.start_branch()
    repo.config.write_text("base=main\n")
    return repo


@pytest.fixture(scope="session")
def plugin_data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("plugin")
    subprocess.run([HOOKS / "install-tools.sh", folder / "tools"], check=True)
    return folder


class SampleRepo:
    def __init__(self, path, plugin_data):
        self.path = path
        self.config = path / ".git" / "coding-standards.sh"
        self.env = {**os.environ, "CLAUDE_PLUGIN_DATA": str(plugin_data)}

    def edit(self, name, content):
        self.write(name, content)
        return self.check(self.path / name)

    def check(self, path):
        return self.run("check-edit.sh", "Edit", file_path=str(path))

    def propose(self, name, tool, **details):
        path = str(self.path / name)
        result = self.run("ask-suppression.sh", tool, file_path=path, **details)
        output = json.loads(result.stdout or "{}").get("hookSpecificOutput", {})
        return output.get("permissionDecision")

    def run(self, script, tool, **tool_input):
        event = {"cwd": str(self.path), "tool_name": tool, "tool_input": tool_input}
        options = {"env": self.env, "capture_output": True, "text": True}
        command = ["sh", HOOKS / script]
        return subprocess.run(command, input=json.dumps(event), check=False, **options)

    def write(self, name, content):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def start_branch(self):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git(*identity, "commit", "-q", "-m", "first")
        self.git("checkout", "-q", "-b", "feature")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.path, check=True)
