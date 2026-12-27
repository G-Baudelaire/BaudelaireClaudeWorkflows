import pytest

from plugins.workflow.tests.results import assert_silent
from plugins.workflow.tests.samples import CALL, LONG, LONG_TS, OLD
from plugins.workflow.tests.temporary_repo import TemporaryRepo

NESTED = "def run():\n if a:\n  for x in y:\n   while b:\n    c()\n"
INNER = "def run() -> None:\n    def inner():\n        print()\n\n    inner()\n"
NESTED_TS = "if (a) { if (b) { if (c) { d(); } } }\n"
OLD_TS = "export function old() {\n  return 1;\n}\n"
NEW_TS = OLD_TS.replace("old()", "old(): number") + OLD_TS.replace("old", "fresh")
OLD_PY = "def old(size) -> None:\n    print(size)\n"
NEW_PY = (
    OLD_PY.replace("size)", "size: int)", 1) + "\n\n" + OLD_PY.replace("old", "fresh")
)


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
    result = repo.lint(name)
    assert expected in result.stdout
    assert "Function old" not in result.stdout


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.py", "def run() -> None:\n" + CALL * 10),
        ("a.rs", "fn run() {}\n"),
        ("a.ts", "console.log();\n"),
        ("a.json", '{\n  "a": 1\n}\n'),
        ("a.md", "# heading\n"),
        (
            "old.py",
            "import json\n\n\n" + OLD.replace("size", "size, _extra: int") + CALL,
        ),
        ("old.json", '{"a": {"b": 2}}\n'),
    ],
)
def test_accepts_clean_or_exempt_files(
    repo: TemporaryRepo, name: str, content: str
) -> None:
    repo.write(name, content)
    assert_silent(repo.lint(name))


def test_reports_missing_linters_without_blocking(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.py", LONG)
    result = repo.lint("a.py")
    assert result.stdout == ""
    assert "ruff could not run: " in result.stderr
    assert "No such file" in result.stderr


def test_says_why_the_json_formatter_could_not_run(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.json", "{}\n")
    errors = repo.lint("a.json").stderr
    assert "biome could not run: " in errors
    assert "No such file" in errors


@pytest.mark.parametrize(
    "name, content, expected",
    [
        ("a.py", "def _add(a: int, b) -> int:\n    return a\n", "parameter `b`"),
        ("a.py", "def _run():\n    print()\n", "private function `_run`"),
        ("test_a.py", "def test_a():\n    print()\n", "public function `test_a`"),
        ("a.py", INNER, "private function `inner`"),
        ("a.ts", "const run = (a: number) => a;\nrun(1);\n", "Missing return type"),
        ("a.ts", "export function run(a): void {}\n", "Missing argument type"),
        ("a.ts", "export const a: any = 1;\n", "Unexpected `any`"),
    ],
)
def test_requires_type_hints(
    repo: TemporaryRepo, name: str, content: str, expected: str
) -> None:
    repo.write(name, content)
    result = repo.lint(name)
    assert expected in result.stdout


def test_accepts_untyped_callbacks_in_typescript(repo: TemporaryRepo) -> None:
    repo.write("a.ts", "console.log([1, 2].map((n) => n * 2));\n")
    assert_silent(repo.lint("a.ts"))


def test_requires_type_hints_without_a_virtual_environment(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", "def run():\n    print()\n")
    assert "public function `run`" in repo.lint("a.py").stdout


def test_reports_only_a_parameter_added_to_an_old_function(repo: TemporaryRepo) -> None:
    repo.write("old.py", OLD.replace("size", "size, extra"))
    errors = repo.lint("old.py").stdout
    assert "parameter `extra`" in errors
    assert "parameter `size`" not in errors
    assert "return type" not in errors


def test_points_at_the_new_line_among_identical_problems(repo: TemporaryRepo) -> None:
    repo.write("old.py", "def fresh(size) -> None:\n    print(size)\n\n\n" + OLD)
    errors = repo.lint("old.py").stdout
    assert "old.py:1:11: unannotated-parameter" in errors
    assert "old.py:5" not in errors


@pytest.mark.parametrize(
    "name, old, new, expected",
    [
        ("a.ts", OLD_TS, NEW_TS, "a.ts:4:8: Missing return type"),
        ("a.py", OLD_PY, NEW_PY, "a.py:5:11: unannotated-parameter"),
    ],
)
def test_reports_a_new_untyped_function_when_an_old_one_is_typed(
    repo: TemporaryRepo, name: str, old: str, new: str, expected: str
) -> None:
    repo.add_to_main(name, old)
    repo.write(name, new)
    assert expected in repo.lint(name).stdout


def test_points_at_the_new_function_when_the_old_one_changed(
    repo: TemporaryRepo,
) -> None:
    repo.add_to_main("a.py", OLD_PY)
    changed = OLD_PY.replace("size)", "size, more: int)", 1)
    repo.write("a.py", OLD_PY.replace("old", "fresh") + "\n\n" + changed)
    errors = repo.lint("a.py").stdout
    assert "a.py:1:11: unannotated-parameter" in errors
    assert "a.py:5:9: unannotated-parameter" not in errors
