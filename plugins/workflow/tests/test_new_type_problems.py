from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.samples import UNTYPED
from plugins.workflow.tests.temporary_repo import TemporaryRepo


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


def test_checks_types_even_when_the_team_runs_basedpyright(repo: TemporaryRepo) -> None:
    repo.configure("true basedpyright")
    repo.write("a.py", UNTYPED.format(name="fresh"))
    assert 'a.py:3: Type of "fresh" is Any (reportAny)' in repo.finish().stderr


def test_accepts_importing_a_file_from_the_same_folder(repo: TemporaryRepo) -> None:
    repo.write("web/sizes.py", "size: int = 1\n")
    repo.write("web/b.py", "from sizes import size\n\nprint(size)\n")
    assert_silent(repo.finish())


def test_reports_an_import_that_cannot_be_found(repo: TemporaryRepo) -> None:
    repo.write("a.py", "from no_such_module import size\n\nprint(size)\n")
    errors = repo.finish().stderr
    assert 'a.py:1: Import "no_such_module" could not be resolved' in errors


def test_skips_types_without_a_virtual_environment(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    repo.write("a.py", UNTYPED.format(name="fresh"))
    result = repo.finish()
    assert result.returncode == 0
    assert "basedpyright needs a .venv" in read_notice(result)


def test_reports_a_missing_type_checker_without_blocking(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.py", "a = 1\n")
    assert "basedpyright could not run" in read_notice(repo.finish())
