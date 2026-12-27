from pathlib import Path

from results import assert_silent, read_notice
from samples import UNTYPED
from temporary_repo import TemporaryRepo


def test_reports_only_new_problems(repo: TemporaryRepo) -> None:
    repo.write("untyped.py", UNTYPED.format(name="old") + "fresh = json.loads('2')\n")
    errors = repo.finish().stderr
    assert 'untyped.py:4: Type of "fresh" is Any (reportAny)' in errors
    assert '"old"' not in errors


def test_points_at_the_new_line_among_identical_problems(repo: TemporaryRepo) -> None:
    old = UNTYPED.format(name="old")
    repo.write("untyped.py", old.replace("old =", "old = json.loads('2')\nold ="))
    errors = repo.finish().stderr
    assert 'untyped.py:3: Type of "old" is Any (reportAny)' in errors
    assert "untyped.py:4" not in errors


def test_finds_the_projects_own_modules(repo: TemporaryRepo) -> None:
    repo.write("sizes/a file.py", "size: int = 1\n")
    repo.write("sizes/__init__.py", "")
    repo.write("src/shapes.py", "shape: int = 1\n")
    imports = "from shapes import shape\nfrom sizes import __name__\n"
    repo.write("b.py", imports + "\nprint(shape)\n")
    assert_silent(repo.finish())


def test_leaves_types_to_the_team_when_it_runs_basedpyright(
    repo: TemporaryRepo,
) -> None:
    repo.configure("true basedpyright")
    repo.write("a.py", UNTYPED.format(name="fresh"))
    assert_silent(repo.finish())


def test_skips_types_without_a_virtual_environment(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", UNTYPED.format(name="fresh"))
    result = repo.finish()
    assert result.returncode == 0
    assert "basedpyright needs a .venv" in read_notice(result)


def test_reports_a_missing_type_checker_without_blocking(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.py", "a = 1\n")
    assert "basedpyright could not run" in read_notice(repo.finish())
