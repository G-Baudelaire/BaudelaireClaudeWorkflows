from pathlib import Path

import pytest
from results import assert_silent, read_notice
from samples import CALL, LONG, LONG_TS, OLD
from temporary_repo import TemporaryRepo

NESTED = "def run():\n if a:\n  for x in y:\n   while b:\n    c()\n"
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
def test_reports_new_problems(
    repo: TemporaryRepo, name: str, content: str, expected: str
) -> None:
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
def test_accepts_clean_or_exempt_files(
    repo: TemporaryRepo, name: str, content: str
) -> None:
    repo.configure("true basedpyright")
    repo.write(name, content)
    assert_silent(repo.finish())


def test_reports_missing_linters_without_blocking(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.py", LONG)
    result = repo.finish()
    assert result.returncode == 0
    assert "ruff could not run" in read_notice(result)
