import fcntl
import json
import os
import re
import sqlite3
import subprocess
import textwrap
from contextlib import closing
from pathlib import Path

import pytest

HOOKS = Path(__file__).parents[1] / "hooks"
SETUP = HOOKS.parent / "skills" / "setup"
CACHE = Path.home() / ".cache" / "coding-standards-tests"
EXISTING = {"allow": ["Bash(ls *)"], "deny": ["Read(/.env)"]}
ALLOWED = ["Edit(/**)", "Skill(workflow:code-review)"]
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
READ = "def {name}({path}):\n    with open({path}) as {file}:\n        return json.load({file})\n"
READ_DECK = READ.format(name="read_deck", path="path", file="file")
LOAD_DECK = READ.format(name="load_deck", path="deck_path", file="handle")
ADD = "def add(a, b):\n    return a + b\n"
WRAPPED = "def make_read_deck():\n" + textwrap.indent(READ_DECK, "    ")
STOP_AFTER_ONE = """
CREATE TABLE vectors (key PRIMARY KEY, vector);
CREATE TRIGGER stop BEFORE INSERT ON vectors
WHEN (SELECT count(*) FROM vectors) = 1
BEGIN SELECT RAISE(ABORT, 'stopped'); END;
"""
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
def test_done_reports_new_problems(repo, name, content, expected):
    repo.write(name, content)
    result = repo.finish()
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
def test_done_accepts_clean_or_exempt_files(repo, name, content):
    repo.configure("true basedpyright")
    repo.write(name, content)
    assert_silent(repo.finish())


def test_done_reports_missing_linters_without_blocking(repo, tmp_path):
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.py", LONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "ruff could not run" in json.loads(result.stdout)["systemMessage"]


def test_done_saves_nothing_without_a_temporary_folder(repo, tmp_path):
    (tmp_path / "mktemp").write_text("#!/bin/sh\nexit 1\n")
    (tmp_path / "mktemp").chmod(0o755)
    repo.env["PATH"] = f"{tmp_path}:{repo.env['PATH']}"
    repo.configure("exit 1")
    repo.write("a.md", "a\n")
    assert repo.finish().returncode == 1
    assert not (repo.path / ".git" / "coding-standards-passed").exists()


def test_done_reports_a_missing_base_branch_without_blocking(repo):
    repo.config.write_text("base=trunk\n")
    repo.write("a.py", "a = 1\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "checks skipped" in json.loads(result.stdout)["systemMessage"]


@pytest.mark.parametrize(
    "name, content, listed",
    [
        ("a.ts", "// eslint-disable-next-line no-console\nrun();\n", "eslint-disable"),
        ("a.rs", "#![allow(dead_code)]\n", "#![allow(dead_code)]"),
        ("web/eslint.config.mjs", "b\n", "web/eslint.config.mjs"),
        (".gitleaksignore", "b\n", ".gitleaksignore"),
        ("tsconfig.build.json", '{\n  "a": 1\n}\n', "tsconfig.build.json"),
        ("ruff.toml", "", "ruff.toml"),
    ],
)
def test_done_lists_silenced_checks_without_blocking(repo, name, content, listed):
    repo.write(name, content)
    result = repo.finish()
    assert result.returncode == 0
    assert listed in json.loads(result.stdout)["systemMessage"]


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.rs", "#[derive(Debug)]\nstruct A;\n"),
        ("a.md", "Use `# noqa` sparingly.\n"),
        ("my-ruff.toml", ""),
    ],
)
def test_done_does_not_list_ordinary_changes(repo, name, content):
    repo.write(name, content)
    assert_silent(repo.finish())


def test_checks_nothing_when_switched_off(repo):
    repo.env["CODING_STANDARDS"] = "off"
    repo.write("a.py", LONG)
    assert_silent(repo.finish())
    assert_silent(repo.review())


def test_does_nothing_before_setup(repo):
    repo.config.unlink()
    repo.write("a.py", LONG)
    assert_silent(repo.finish())
    assert_silent(repo.review())
    assert_silent(repo.start("SessionStart"))


def test_does_nothing_outside_a_repo(repo, tmp_path):
    repo.path = tmp_path
    repo.write("a.py", LONG)
    assert_silent(repo.finish())
    assert_silent(repo.review())
    assert_silent(repo.start("SessionStart"))


@pytest.mark.parametrize("name", ["common.sh", "changes.sh"])
def test_loading_a_shared_file_has_no_effect(repo, name):
    repo.config.write_text("echo ran the config\n")
    folder = repo.path.resolve() / "old"
    script = '. "$0"; cat; pwd -P; echo "${changed-no changes}"'
    environment = {**repo.env, "CODING_STANDARDS": "off"}
    options = {"cwd": folder, "env": environment, "text": True}
    command = ["sh", "-c", script, HOOKS / name]
    output = subprocess.check_output(command, input='{"cwd": "/"}\n', **options)
    assert output == f'{{"cwd": "/"}}\n{folder}\nno changes\n'


@pytest.mark.parametrize("event", ["SessionStart", "SubagentStart"])
def test_loads_the_rules(repo, event):
    output = json.loads(repo.start(event).stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == event
    assert "Class names should be nouns." in output["additionalContext"]


def test_loads_only_the_docs_folder_when_switched_off(repo):
    repo.env["CODING_STANDARDS"] = "off"
    output = json.loads(repo.start("SessionStart").stdout)["hookSpecificOutput"]
    assert "/.claude.local`" in output["additionalContext"]
    assert "Class names should be nouns." not in output["additionalContext"]


def test_says_where_the_private_docs_are(repo):
    repo.write(".claude.local/docs/adr/0001-a.md", "# A\n")
    repo.write(".claude.local/.scratch/a/spec.md", "# A\n")
    output = json.loads(repo.start("SessionStart").stdout)["hookSpecificOutput"]
    context = output["additionalContext"]
    assert f"live in `{repo.path.resolve()}/.claude.local`" in context
    assert "\n- docs/adr/0001-a.md" in context
    assert "spec.md" not in context


def test_a_worktree_uses_the_main_checkouts_config(repo, tmp_path):
    repo.configure("echo from main; exit 1")
    main = repo.path
    repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    repo.path = tmp_path / "ticket"
    repo.write("a.md", "a\n")
    assert "from main" in repo.finish().stderr
    context = json.loads(repo.start("SubagentStart").stdout)["hookSpecificOutput"]
    assert f"{main.resolve()}/.claude.local" in context["additionalContext"]


def test_review_reports_everything_at_once(repo):
    repo.configure("echo bad style; exit 1")
    repo.write("a.py", LONG + "import os  # noqa\n")
    repo.write("ruff.toml", "")
    for _ in range(4):
        output = repo.review().stdout
        assert output.startswith(f"Branch point: {repo.find_commit('main')}")
        assert "a.py:1:1: CFQ001" in output
        assert "bad style" in output
        assert output.count("a.py: # noqa") == 1
        assert "Linter settings changed on this branch:\nruff.toml" in output


def test_review_lists_silenced_checks_even_after_they_passed(repo):
    repo.write("a.py", "import os  # noqa\n")
    for _ in range(2):
        output = repo.review().stdout
        assert "Finish checks: nothing failed" in output
        assert output.count("a.py: # noqa") == 1
    assert_silent(repo.finish())


def test_review_reports_skipped_checks(repo):
    repo.configure("no-such-tool")
    repo.write("a.md", "a\n")
    assert "no-such-tool could not run" in repo.review().stdout


def test_review_lists_existing_functions_similar_to_a_new_one(repo):
    repo.add_to_main("deck.py", ADD + "\n\n" + READ_DECK)
    repo.write("notes.py", LOAD_DECK)
    assert list_pairs(repo.review()) == ["notes.py:1 load_deck ~ deck.py:5 read_deck"]


def test_review_compares_a_changed_function(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.add_to_main("notes.py", ADD)
    repo.write("notes.py", LOAD_DECK)
    assert list_pairs(repo.review()) == ["notes.py:1 load_deck ~ deck.py:1 read_deck"]


def test_review_compares_new_functions_with_each_other_once(repo):
    repo.write("deck.py", READ_DECK)
    repo.write("notes.py", LOAD_DECK)
    assert list_pairs(repo.review()) == ["deck.py:1 read_deck ~ notes.py:1 load_deck"]


def test_review_lists_a_copy_of_an_existing_function(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.write("copy.py", READ_DECK)
    repo.write("deck.py", READ_DECK + "\n\n" + ADD)
    assert list_pairs(repo.review()) == ["copy.py:1 read_deck ~ deck.py:1 read_deck"]


def test_review_ignores_similar_functions_already_on_main(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.add_to_main("notes.py", LOAD_DECK)
    repo.write("notes.py", LOAD_DECK + "\n\n" + ADD)
    assert list_pairs(repo.review()) == []


def test_review_ignores_a_moved_function(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.add_to_main("notes.py", LOAD_DECK)
    (repo.path / "notes.py").rename(repo.path / "moved.py")
    assert list_pairs(repo.review()) == []


def test_review_ignores_a_function_similar_to_the_one_around_it(repo):
    repo.write("deck.py", WRAPPED)
    assert list_pairs(repo.review()) == []


def test_review_compares_test_helpers_but_not_tests(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.write("test_a.py", LOAD_DECK.replace("load_deck", "test_load_deck"))
    repo.write("test_b.py", LOAD_DECK)
    pairs = list_pairs(repo.review())
    assert pairs == ["test_b.py:1 load_deck ~ deck.py:1 read_deck"]


def test_review_lists_at_most_three_matches_for_a_function(repo):
    for number in range(5):
        repo.add_to_main(f"deck{number}.py", READ_DECK)
    repo.write("notes.py", LOAD_DECK)
    assert len(list_pairs(repo.review())) == 3


def test_review_skips_ignored_and_broken_files(repo):
    repo.write("ignored.py", READ_DECK)
    repo.write("broken.py", READ_DECK + "def (:\n")
    repo.write("notes.py", LOAD_DECK)
    assert list_pairs(repo.review()) == []


def test_review_carries_on_without_the_model(repo, tmp_path):
    repo.write("a.py", READ_DECK + "import os  # noqa\n")
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    output = repo.review().stdout
    assert "Similar functions: could not run" in output
    assert "a.py: # noqa" in output


def test_find_similar_compares_the_whole_repo(repo):
    repo.add_to_main("deck.py", READ_DECK)
    repo.add_to_main("notes.py", LOAD_DECK)
    pairs = list_pairs(repo.find_similar())
    assert pairs == ["deck.py:1 read_deck ~ notes.py:1 load_deck"]


def test_find_similar_reuses_saved_vectors(repo, plugin_data, tmp_path):
    repo.write("deck.py", READ_DECK)
    repo.write("notes.py", LOAD_DECK)
    expected = repo.find_similar().stdout
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "python").symlink_to(plugin_data / "tools" / "python")
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    assert "load_deck" in expected
    assert repo.find_similar().stdout == expected
    repo.write("add.py", ADD)
    assert "could not run" in repo.find_similar().stdout


def test_review_lists_a_copy_pasted_into_the_same_file(repo):
    first = "class A:\n" + textwrap.indent(READ_DECK, "    ")
    repo.add_to_main("deck.py", first)
    repo.write("deck.py", first + "\n\n" + first.replace("A", "B"))
    assert len(list_pairs(repo.review())) == 1


def test_review_lists_a_copy_of_a_moved_function(repo):
    repo.add_to_main("deck.py", READ_DECK)
    (repo.path / "deck.py").rename(repo.path / "moved.py")
    repo.write("pasted.py", READ_DECK)
    pairs = list_pairs(repo.review())
    assert pairs == ["pasted.py:1 read_deck ~ moved.py:1 read_deck"]


def test_review_ignores_line_endings(repo):
    both = (READ_DECK + "\n\n" + LOAD_DECK).replace("\n", "\r\n")
    repo.add_to_main(".gitattributes", "*.py text eol=crlf\n")
    repo.add_to_main("deck.py", both)
    repo.write("deck.py", both + "X = 1\r\n")
    assert list_pairs(repo.review()) == []


def test_review_compares_functions_since_a_given_commit(repo):
    start = repo.find_commit("HEAD")
    repo.add_to_main("deck.py", READ_DECK)
    repo.add_to_main("load.py", LOAD_DECK)
    assert list_pairs(repo.review()) == []
    pairs = list_pairs(repo.review(start))
    assert pairs == ["deck.py:1 read_deck ~ load.py:1 load_deck"]


def test_review_reports_an_unknown_commit(repo):
    output = repo.review("no-such-commit").stdout
    assert "Similar functions: could not run" in output


def test_find_similar_ignores_links(repo):
    repo.write("deck.py", READ_DECK)
    (repo.path / "link.py").symlink_to("deck.py")
    assert list_pairs(repo.find_similar()) == []


@pytest.mark.parametrize(
    "start, encoding", [("", "utf-8-sig"), ("# coding: latin-1\nX = 'é'\n", "latin-1")]
)
def test_find_similar_reads_other_encodings(repo, start, encoding):
    repo.write("deck.py", READ_DECK)
    (repo.path / "load.py").write_text(start + LOAD_DECK, encoding=encoding)
    assert len(list_pairs(repo.find_similar())) == 1


def test_find_similar_lists_the_highest_scores_first(repo):
    repo.write("a.py", READ_DECK)
    repo.write("b.py", LOAD_DECK)
    repo.write("c.py", LOAD_DECK)
    output = repo.find_similar().stdout
    scores = re.findall(r"^[01]\.\d\d", output, re.MULTILINE)
    assert len(set(scores)) > 1
    assert scores == sorted(scores, reverse=True)


def test_find_similar_carries_on_after_an_interruption(repo):
    repo.write("deck.py", READ_DECK)
    repo.write("load.py", LOAD_DECK)
    with closing(repo.open_vectors()) as database:
        database.executescript(STOP_AFTER_ONE)
        assert "could not run" in repo.find_similar().stdout
        assert database.execute("SELECT count(*) FROM vectors").fetchone() == (1,)
        database.execute("DROP TRIGGER stop")
    assert len(list_pairs(repo.find_similar())) == 1


def test_find_similar_says_how_to_fix_a_damaged_database(repo):
    repo.write("deck.py", READ_DECK)
    repo.write(".claude.local/functions.db", "not a database" * 100)
    output = repo.find_similar().stdout
    assert "could not run" in output
    assert "Delete" in output
    assert "functions.db" in output


def test_find_similar_does_nothing_before_setup(repo):
    repo.config.unlink()
    assert_silent(repo.find_similar())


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


def test_done_does_not_run_again_after_a_commit(repo, tmp_path):
    log = tmp_path / "log"
    repo.configure(f"echo run >> {log}")
    repo.write("a.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.commit()
    assert_silent(repo.finish())
    assert log.read_text() == "run\n"


def test_done_runs_the_team_checks_once_failing_tests_are_committed(repo):
    repo.configure("echo red; exit 1")
    repo.write("test_size.py", "a = 1\n")
    assert_silent(repo.finish())
    repo.commit()
    assert "red" in repo.finish().stderr


def test_done_leaves_the_index_alone(repo):
    repo.write("a.md", "a\n")
    assert_silent(repo.finish())
    assert repo.list_untracked() == "?? a.md\n"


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
    "command",
    ["git push", "cd web && git -C . push --force", "CI=1 git push 2>&1 | tail"],
)
def test_push_checks_run_for_a_push(repo, command):
    repo.configure(push_checks="exit 1")
    assert repo.push(command).returncode == 2


@pytest.mark.parametrize(
    "command",
    ["git stash push", "git log $(date)", 'git commit -m "check before git push"'],
)
def test_push_checks_ignore_other_commands(repo, command):
    repo.configure(push_checks="exit 1")
    assert_silent(repo.push(command))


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


def test_setup_tries_nothing_on_another_branch(repo):
    repo.configure("true")
    repo.write("a.md", "a\n")
    repo.commit()
    result = repo.try_checks()
    assert result.returncode == 1
    assert result.stdout == "Not tried: main is not checked out.\n"


def test_setup_tries_nothing_with_uncommitted_changes(repo):
    repo.configure("true")
    repo.git("checkout", "-q", "main")
    repo.write("a.md", "a\n")
    result = repo.try_checks()
    assert result.returncode == 1
    assert result.stdout == "Not tried: there are uncommitted changes.\n"


def test_setup_keeps_existing_settings(repo):
    settings = write_settings_over(repo, {"model": "opus", "permissions": EXISTING})
    assert settings["model"] == "opus"
    assert settings["permissions"]["deny"] == ["Read(/.env)"]
    assert settings["permissions"]["allow"] == ["Bash(ls *)", *ALLOWED]


def test_setup_allows_only_simple_team_checks(repo):
    repo.configure("make lint", "jest $changed", "a && b", push_checks="make lint")
    settings = write_settings_over(repo, write_settings_over(repo, {}))
    allowed = [*ALLOWED, "Bash(make lint)", "Bash(jest *)"]
    assert settings["permissions"]["allow"] == allowed
    assert settings["permissions"]["ask"] == ["Edit(/.claude.local/checks.sh)"]
    assert list(settings["permissions"]) == ["allow", "ask"]
    assert settings["attribution"]["commit"] == ""
    assert "settings" not in repo.list_untracked()


def test_setup_hides_the_private_folder_once(repo):
    repo.write(".git/info/exclude", "")
    repo.write_settings()
    repo.write_settings()
    exclude = (repo.path / ".git" / "info" / "exclude").read_text()
    assert exclude.count("/.claude.local/\n") == 1
    assert ".claude.local" not in repo.list_untracked()


def test_setup_hides_the_private_folder_when_the_team_tracks_settings(repo):
    repo.write(".git/info/exclude", "")
    repo.write(".claude/settings.local.json", "{}")
    repo.git("add", "-f", ".claude")
    repo.write_settings()
    assert ".claude.local" not in repo.list_untracked()


def test_setup_page_suggests_files_not_banned_yet(repo):
    write_settings_over(repo, {"permissions": EXISTING})
    repo.config.write_text("base=main\nsecret_files='.env\nconfig/a.key'\n")
    text = Path(repo.write_page().stdout.strip()).read_text()
    suggested = text.split("Suggested, not banned yet")[1]
    assert "Read(/config/a.key)" in suggested
    assert "Read(/.env)" not in suggested
    assert "Read(/.env)" in text


def test_setup_leaves_tracked_settings_alone(repo):
    repo.write(".claude/settings.local.json", "{}")
    repo.git("add", "-f", ".claude")
    assert "the team tracks" in repo.write_settings().stdout
    settings = repo.path / ".claude" / "settings.local.json"
    assert settings.read_text() == "{}"


def test_setup_leaves_broken_settings_alone(repo):
    repo.write(".claude/settings.local.json", "{broken")
    assert repo.write_settings().returncode != 0
    settings = repo.path / ".claude" / "settings.local.json"
    assert settings.read_text() == "{broken"


def test_tools_are_installed_once(plugin_data):
    command = [HOOKS / "install-tools.sh", plugin_data / "tools"]
    output = subprocess.check_output(command, text=True)
    assert output == "Tools already installed\n"


def test_tools_are_not_marked_installed_after_a_failure(tmp_path):
    folder = tmp_path / "python" / "bin"
    folder.mkdir(parents=True)
    for name in ["npm", "uv", "shasum", "uncomment"]:
        (folder / name).write_text("#!/bin/sh\necho fake\n")
        (folder / name).chmod(0o755)
    environment = {**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}
    command = ["sh", HOOKS / "install-tools.sh", tmp_path]
    assert subprocess.run(command, check=False, env=environment).returncode != 0
    assert not (tmp_path / "version").exists()


def write_settings_over(repo, old):
    repo.write(".claude/settings.local.json", json.dumps(old))
    assert repo.write_settings().returncode == 0
    return json.loads((repo.path / ".claude" / "settings.local.json").read_text())


def list_pairs(result):
    assert "Similar functions: " in result.stdout
    assert "could not run" not in result.stdout
    return re.findall(r"^[01]\.\d\d (.+ ~ .+)$", result.stdout, re.MULTILINE)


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
    return repo


@pytest.fixture
def rust(tmp_path, plugin_data):
    repo = SampleRepo(tmp_path / "rust", plugin_data)
    repo.write("app/Cargo.toml", CARGO)
    repo.write("app/src/lib.rs", RUST)
    repo.write(".gitignore", "target\nCargo.lock\n")
    repo.start_branch()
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
        self.config = path / ".claude.local" / "checks.sh"
        data = {"CLAUDE_PLUGIN_DATA": str(plugin_data), "CODING_STANDARDS": "on"}
        self.env = {**os.environ, **data}

    def configure(self, *checks, push_checks=""):
        lines = "\n".join(checks)
        settings = f"base=main\nchecks='{lines}'\npush_checks='{push_checks}'\n"
        self.config.write_text(settings)

    def finish(self, **details):
        return self.send("check-done.sh", details)

    def review(self, *since):
        return self.report("check-review.sh", *since)

    def open_vectors(self):
        return sqlite3.connect(self.config.parent / "functions.db", isolation_level=None)

    def find_similar(self):
        return self.report("find-similar.sh")

    def report(self, script, *arguments):
        data = self.env["CLAUDE_PLUGIN_DATA"]
        command = ["sh", HOOKS / script, data, *arguments]
        options = {"env": self.env, "capture_output": True, "text": True}
        return subprocess.run(command, cwd=self.path, check=False, **options)

    def find_commit(self, name):
        command = ["git", "rev-parse", name]
        return subprocess.check_output(command, cwd=self.path, text=True).strip()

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
        self.write(".git/info/exclude", "/.claude.local/\n")
        self.write(".claude.local/checks.sh", "base=main\n")

    def add_to_main(self, name, content):
        self.write(name, content)
        self.commit()
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def commit(self):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.git("add", "-A")
        self.git(*identity, "commit", "-q", "-m", "change")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.path, check=True)
