import fcntl
import json
import os
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).parents[1] / "hooks"
SETUP = HOOKS.parent / "skills" / "setup"
CACHE = Path.home() / ".cache" / "coding-standards-tests"
EXISTING = {"allow": ["Bash(ls *)"], "deny": ["Read(/.env)"]}
CALL = "    a()\n"
LONG = "def run():\n" + CALL * 11
OLD = "def old(size):\n" + CALL * 40
NESTED = "def run():\n if a:\n  for x in y:\n   while b:\n    c()\n"
LONG_TS = "function run() {\n" + "  a();\n" * 11 + "}\n"
LOCK = 'version = 1\n\n[[package]]\nname = "jinja2"\nversion = "%s"\n'
LOCK += 'source = { registry = "https://pypi.org/simple" }\n'
CARGO = '[package]\nname = "app"\nversion = "0.1.0"\nedition = "2021"\n'
CALLS = "    call();\n" * 40
OLD_TOKEN = "a=ghp_" + "a8Fk29dLmQ0xZr7TbV5nYc3WjH6sPeU1gK4i"
NEW_TOKEN = "a=ghp_" + "k4Rw81sNpX6vJq2HdB9mTf7ZyC3gLuE5aM0o"
RUST = f"#![deny(warnings)]\npub fn call() {{}}\npub fn old_long() {{\n{CALLS}}}\n"
NESTED_RUST = (
    "pub fn deep(b: bool) {\n    if b {\n        for _ in 0..2 {\n"
    "            if b {\n                call();\n            }\n        }\n    }\n}\n"
)
UNTYPED = "import json\n\n{name} = json.loads('1')\n"
NESTED_TS = "if (a) { if (b) { if (c) { d(); } } }\n"


@pytest.mark.parametrize(
    "name, content, expected",
    [
        ("a.py", LONG, "length 11 that exceeds max allowed length 10"),
        ("a.py", NESTED, "Too many nested blocks"),
        ("a.py", "x = 1  # why\n", "a.py:1: Remove this comment: # why"),
        ("a.py", "def run(:\n", "a.py"),
        ("a.rs", "// why\nfn run() {}\n", "Remove this comment: // why"),
        ("a.ts", LONG_TS, "Maximum allowed is 10"),
        ("a.ts", NESTED_TS, "nested too deeply"),
        ("a.ts", "function (\n", "a.ts"),
        ("a folder/a.tsx", "// why\nrun();\n", "a folder/a.tsx:1: Remove this comment"),
        ("a.json", '{"a": {"b": 1}}\n', "a.json:1: Put every key"),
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
        ("a.py", "", "# gitleaks:allow"),
        ("web/eslint.config.mjs", "a", "b"),
        (".gitleaksignore", "a", "b"),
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
    assert_silent(repo.start("SessionStart"))


@pytest.mark.parametrize("event", ["SessionStart", "SubagentStart"])
def test_loads_the_rules(repo, event):
    output = json.loads(repo.start(event).stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == event
    assert "Class names should be nouns." in output["additionalContext"]


def test_done_checks_files_changed_outside_the_edit_tool(repo):
    repo.write("a file.py", LONG)
    repo.write("i.ts", "run();\n")
    repo.write("[id].ts", LONG_TS)
    result = repo.finish()
    assert result.returncode == 2
    assert "a file.py:1:1: CFQ" in result.stderr
    assert "[id].ts:1:1: The function" in result.stderr


def test_done_runs_the_team_checks(repo):
    repo.configure("echo bad style; exit 1", "true", 'echo "saw $changed"; exit 3')
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 2
    assert "bad style" in result.stderr
    assert "saw a.py" in result.stderr


def test_done_reports_missing_team_tools_without_blocking(repo):
    repo.configure("no-such-tool")
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "no-such-tool could not run" in json.loads(result.stdout)["systemMessage"]


def test_done_runs_again_only_after_a_change(repo, tmp_path):
    log = tmp_path / "log"
    repo.configure(f"echo run >> {log}")
    assert_silent(repo.finish())
    assert not log.exists()
    for content in ("a = 1\n", "a = 1\n", "a = 2\n"):
        repo.write("a.py", content)
        assert_silent(repo.finish())
    assert log.read_text() == "run\nrun\n"


def test_done_allows_failing_tests_until_code_changes(repo):
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.write("size.py", "a = 1\n")
    assert "red" in repo.finish().stderr


@pytest.mark.parametrize(
    "failures, retried",
    [
        ([5, 5, 5], [True, True, False]),
        ([5, 4, 4, 4], [True, True, True, False]),
        ([5, 3, 4, 3], [True, True, True, False]),
        (range(20, 10, -1), [True] * 9 + [False]),
    ],
)
def test_retries_until_progress_stops(repo, failures, retried):
    results = [
        repo.may_retry(failing, continuing=number > 0)
        for number, failing in enumerate(failures)
    ]
    assert results == retried


def test_done_pauses_without_progress(repo):
    repo.configure("echo 5 failed; exit 1")
    repo.write("a.py", "a = 1\n")
    results = [repo.finish(stop_hook_active=active) for active in (False, True, True)]
    assert [result.returncode for result in results] == [2, 2, 0]
    assert json.loads(results[-1].stdout)["continue"] is False


def test_done_counts_again_after_a_new_message(repo):
    repo.write("a.py", LONG)
    for continuing in (False, True, False, True):
        assert repo.finish(stop_hook_active=continuing).returncode == 2
    paused = json.loads(repo.finish(stop_hook_active=True).stdout)
    assert "CFQ" in paused["stopReason"]


def test_done_lists_new_suppressions_without_blocking(repo):
    repo.write("a.py", "import os  # noqa\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "a.py: # noqa" in json.loads(result.stdout)["systemMessage"]
    assert_silent(repo.finish())


def test_done_reports_only_new_secrets(repo):
    repo.write("old.env", OLD_TOKEN + "\nb=1\n")
    assert_silent(repo.finish())
    repo.write("a file.yaml", NEW_TOKEN)
    result = repo.finish()
    assert result.returncode == 2
    assert "a file.yaml: Remove this secret: github-pat" in result.stderr
    assert "old.env" not in result.stderr
    assert NEW_TOKEN not in result.stderr


def test_done_reports_only_new_vulnerabilities(repo):
    repo.write("old/uv.lock", LOCK % "2.10.0" + "\n")
    assert_silent(repo.finish())
    repo.write("new/uv.lock", LOCK % "2.10")
    result = repo.finish()
    assert result.returncode == 2
    assert "new/uv.lock: Vulnerable dependency: jinja2 PYSEC-" in result.stderr
    assert "old/uv.lock" not in result.stderr


def test_done_reports_missing_security_tools_without_blocking(repo, tmp_path):
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.yaml", NEW_TOKEN)
    result = repo.finish()
    assert result.returncode == 0
    message = json.loads(result.stdout)["systemMessage"]
    assert "gitleaks could not run" in message
    assert "osv-scanner could not run" in message


def test_done_reports_only_new_type_problems(repo):
    repo.write("untyped.py", UNTYPED.format(name="old") + "fresh = json.loads('2')\n")
    errors = repo.finish().stderr
    assert 'untyped.py:4: Type of "fresh" is Any (reportAny)' in errors
    assert '"old"' not in errors


def test_done_points_at_the_new_line_among_identical_type_problems(repo):
    old = UNTYPED.format(name="old")
    repo.write("untyped.py", old.replace("old =", "old = json.loads('2')\nold ="))
    errors = repo.finish().stderr
    assert 'untyped.py:3: Type of "old" is Any (reportAny)' in errors
    assert "untyped.py:4" not in errors


def test_done_finds_the_projects_own_modules(repo):
    repo.write("sizes/a file.py", "size: int = 1\n")
    repo.write("sizes/__init__.py", "")
    repo.write("src/shapes.py", "shape: int = 1\n")
    repo.write("b.py", "from shapes import shape\nfrom sizes import __name__\n\nprint(shape)\n")
    assert_silent(repo.finish())


def test_done_leaves_types_to_the_team_when_it_runs_basedpyright(repo):
    repo.configure("true basedpyright")
    repo.write("a.py", UNTYPED.format(name="fresh"))
    assert_silent(repo.finish())


def test_done_skips_types_without_a_virtual_environment(repo):
    (repo.path / ".venv").unlink()
    repo.write("a.py", UNTYPED.format(name="fresh"))
    result = repo.finish()
    assert result.returncode == 0
    message = json.loads(result.stdout)["systemMessage"]
    assert "basedpyright needs a .venv" in message


def test_done_reports_a_missing_type_checker_without_blocking(repo, tmp_path):
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.py", "a = 1\n")
    message = json.loads(repo.finish().stdout)["systemMessage"]
    assert "basedpyright could not run" in message


def test_push_runs_the_full_pipeline(repo):
    repo.configure("echo quick; exit 1", push_checks="echo full; exit 1")
    result = repo.push("git push -u origin feature")
    assert result.returncode == 2
    assert "full" in result.stderr
    assert "quick" not in result.stderr


@pytest.mark.parametrize(
    "command, runs",
    [
        ("git push", True),
        ("cd web && git -C . push --force", True),
        ("CI=1 git push 2>&1 | tail", True),
        ("git stash push", False),
        ("git log $(date)", False),
        ('git commit -m "check before git push"', False),
    ],
)
def test_push_checks_run_only_for_a_push(repo, command, runs):
    repo.configure(push_checks="exit 1")
    assert (repo.push(command).returncode == 2) is runs


def test_push_reports_secrets_removed_in_a_later_commit(repo):
    repo.write("a file.yaml", NEW_TOKEN)
    repo.commit()
    repo.write("a file.yaml", "a=1\n")
    repo.commit()
    assert_silent(repo.finish())
    result = repo.push("git push")
    assert result.returncode == 2
    assert "a file.yaml: Remove this secret from commit" in result.stderr
    assert "old.env" not in result.stderr
    assert NEW_TOKEN not in result.stderr


def test_push_runs_the_done_checks_without_using_up_attempts(repo):
    repo.write("a.py", LONG)
    for _ in range(4):
        result = repo.push("git push")
        assert result.returncode == 2
        assert "a.py:1:1: CFQ001" in result.stderr


def test_push_must_be_separate_from_the_commit(repo):
    result = repo.push("git add -A && git commit -m x && git push")
    assert result.returncode == 2
    assert "separate command" in result.stderr


def test_push_reports_missing_tools_without_blocking(repo, tmp_path):
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.configure(push_checks="no-such-tool")
    result = repo.push("git push")
    assert result.returncode == 0
    message = json.loads(result.stdout)["systemMessage"]
    assert "gitleaks could not run" in message
    assert "no-such-tool could not run" in message


def test_done_exempts_old_rust_problems(rust):
    grown = RUST.replace("old_long() {", "old_long() {\n    call();")
    rust.write("app/src/lib.rs", grown + "pub fn small() {}\n")
    assert_silent(rust.finish())


def test_done_reports_only_new_rust_problems(rust):
    fresh = "pub fn fresh() {\n" + "    call();\n" * 11 + "}\n"
    rust.write("app/src/lib.rs", RUST + fresh + NESTED_RUST)
    errors = rust.finish().stderr
    assert "app/src/lib.rs: this function has too many lines (limit 10): fn fresh" in errors
    assert "app/src/lib.rs: this block is too nested" in errors
    assert "old_long" not in errors


def test_done_reports_rust_that_does_not_compile_as_skipped(rust):
    rust.write("app/src/lib.rs", "pub fn broken() -> u8 {}\n")
    message = json.loads(rust.finish().stdout)["systemMessage"]
    assert "cargo clippy could not run in app" in message


def test_setup_page_explains_the_config(repo):
    settings = "base=main\nchecks='a <b> && c | d'\nleft_out='deploy: x'\n"
    repo.config.write_text(settings)
    page = Path(repo.write_page().stdout.strip())
    text = page.read_text()
    assert "<li><code>a &lt;b&gt; &amp;&amp; c | d</code></li>" in text
    assert "<li>deploy: x</li>" in text
    assert "<p>None</p>" in text
    assert "<li>Class names should be nouns.</li>" in text
    assert ".html" not in repo.list_untracked()


def test_setup_page_rejects_a_broken_config(repo):
    repo.config.write_text("checks='it's broken\n")
    assert repo.write_page().returncode != 0


def test_setup_tries_each_check_once(repo):
    repo.git("checkout", "-q", "main")
    repo.configure("true", "echo bad; exit 1", "no-such-tool", push_checks="true")
    output = repo.try_checks().stdout
    assert output.count("PASSED") == 1
    assert "s: echo bad; exit 1\n    bad\n" in output
    assert "COULD NOT RUN" in output


def test_setup_stops_when_a_check_edits_files(repo):
    repo.git("checkout", "-q", "main")
    repo.configure('test -n "$changed" && echo >> old.py', "echo next")
    output = repo.try_checks().stdout
    assert "STOPPED: that command changed files:\n M old.py" in output
    assert "echo next" not in output


@pytest.mark.parametrize("state", ["another branch", "uncommitted changes"])
def test_setup_tries_nothing_with(repo, state):
    repo.configure("true")
    if state == "another branch":
        repo.write("a.md", "a\n")
        repo.commit()
    else:
        repo.git("checkout", "-q", "main")
        repo.write("a.md", "a\n")
    result = repo.try_checks()
    assert result.returncode == 1
    assert "Not tried" in result.stdout


def test_setup_keeps_existing_settings(repo):
    settings = write_settings_over(repo, {"model": "opus", "permissions": EXISTING})
    assert settings["model"] == "opus"
    assert settings["permissions"]["deny"] == ["Read(/.env)"]
    assert settings["permissions"]["allow"] == ["Bash(ls *)", "Edit(/**)"]


def test_setup_allows_only_simple_team_checks(repo):
    repo.configure("make lint", "jest $changed", "a && b", push_checks="make lint")
    settings = write_settings_over(repo, write_settings_over(repo, {}))
    allowed = ["Edit(/**)", "Bash(make lint)", "Bash(jest *)"]
    assert settings["permissions"]["allow"] == allowed
    assert settings["permissions"]["disableAutoMode"] == "disable"
    assert settings["attribution"]["commit"] == ""
    assert "settings" not in repo.list_untracked()


def test_setup_page_suggests_files_not_banned_yet(repo):
    write_settings_over(repo, {"permissions": EXISTING})
    repo.config.write_text("base=main\nsecret_files='.env\nconfig/a.key'\n")
    text = Path(repo.write_page().stdout.strip()).read_text()
    suggested = text.split("Suggested, not banned yet")[1]
    assert "Read(/config/a.key)" in suggested
    assert "Read(/.env)" not in suggested
    assert "Read(/.env)" in text


@pytest.mark.parametrize("tracked", [True, False])
def test_setup_leaves_settings_alone_when(repo, tracked):
    repo.write(".claude/settings.local.json", "{}" if tracked else "{broken")
    if tracked:
        repo.git("add", "-f", ".claude")
    assert repo.write_settings().returncode != 0
    settings = repo.path / ".claude" / "settings.local.json"
    assert settings.read_text() in ("{}", "{broken")


def test_tools_are_installed_once(plugin_data):
    command = [HOOKS / "install-tools.sh", plugin_data / "tools"]
    output = subprocess.check_output(command, text=True)
    assert output == "Tools already installed\n"


def write_settings_over(repo, old):
    repo.write(".claude/settings.local.json", json.dumps(old))
    assert repo.write_settings().returncode == 0
    return json.loads((repo.path / ".claude" / "settings.local.json").read_text())


def assert_silent(result):
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.fixture
def repo(tmp_path, plugin_data):
    repo = SampleRepo(tmp_path / "repo", plugin_data)
    repo.write("old.py", OLD)
    repo.write("old.json", '{"a": {"b": 1}}\n')
    repo.write("old.env", OLD_TOKEN)
    repo.write("old/uv.lock", LOCK % "2.10")
    repo.write("untyped.py", UNTYPED.format(name="old"))
    repo.link_packages(plugin_data / "tools" / "python")
    repo.start_branch()
    repo.config.write_text("base=main\n")
    return repo


@pytest.fixture
def rust(tmp_path, plugin_data):
    repo = SampleRepo(tmp_path / "rust", plugin_data)
    repo.write("app/Cargo.toml", CARGO)
    repo.write("app/src/lib.rs", RUST)
    repo.write(".gitignore", "target\nCargo.lock\n")
    repo.start_branch()
    repo.config.write_text("base=main\n")
    return repo


@pytest.fixture(scope="session")
def plugin_data():
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        subprocess.run([HOOKS / "install-tools.sh", CACHE / "tools"], check=True)
    return CACHE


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

    def configure(self, *checks, push_checks=""):
        lines = "\n".join(checks)
        settings = f"base=main\nchecks='{lines}'\npush_checks='{push_checks}'\n"
        self.config.write_text(settings)

    def finish(self, **details):
        return self.send("check-done.sh", details)

    def may_retry(self, failures, continuing):
        arguments = [str(failures), str(continuing).lower()]
        command = ["sh", HOOKS / "may-retry.sh", *arguments]
        return subprocess.run(command, cwd=self.path, check=False).returncode == 0

    def start(self, event):
        return self.send("load-rules.sh", {"hook_event_name": event})

    def push(self, command):
        details = {"tool_name": "Bash", "tool_input": {"command": command}}
        event = {"hook_event_name": "PreToolUse", **details}
        return self.send("check-push.sh", event)

    def write_page(self):
        return self.set_up("write-page.sh")

    def write_settings(self):
        return self.set_up("write-settings.sh")

    def try_checks(self):
        return self.set_up("try-checks.sh")

    def set_up(self, script):
        options = {"cwd": self.path, "capture_output": True, "text": True}
        return subprocess.run(["sh", SETUP / script], check=False, **options)

    def list_untracked(self):
        command = ["git", "status", "--short"]
        return subprocess.check_output(command, cwd=self.path, text=True)

    def run(self, script, tool, **tool_input):
        return self.send(script, {"tool_name": tool, "tool_input": tool_input})

    def send(self, script, details):
        event = {"cwd": str(self.path), **details}
        options = {"env": self.env, "capture_output": True, "text": True}
        command = ["sh", HOOKS / script]
        return subprocess.run(command, input=json.dumps(event), check=False, **options)

    def write(self, name, content):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def link_packages(self, folder):
        self.write(".gitignore", "ignored.py\n.venv\n")
        (self.path / ".venv").symlink_to(folder)

    def start_branch(self):
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("checkout", "-q", "-b", "feature")

    def commit(self):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.git("add", "-A")
        self.git(*identity, "commit", "-q", "-m", "change")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.path, check=True)
