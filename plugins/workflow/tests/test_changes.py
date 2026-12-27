import pytest

from plugins.workflow.tests.results import assert_silent, read_notice
from plugins.workflow.tests.temporary_repo import TemporaryRepo


@pytest.mark.parametrize(
    "name, content, listed",
    [
        (
            "a.ts",
            "// eslint-disable-next-line no-console\nconsole.log();\n",
            "eslint-disable",
        ),
        ("a.rs", "#![allow(dead_code)]\n", "#![allow(dead_code)]"),
        ("web/eslint.config.mjs", "b\n", "web/eslint.config.mjs"),
        (".gitleaksignore", "b\n", ".gitleaksignore"),
        ("tsconfig.build.json", '{\n  "a": 1\n}\n', "tsconfig.build.json"),
        ("ruff.toml", "", "ruff.toml"),
    ],
)
def test_lists_silenced_checks_without_blocking(
    repo: TemporaryRepo, name: str, content: str, listed: str
) -> None:
    repo.write(name, content)
    result = repo.finish()
    assert result.returncode == 0
    assert listed in read_notice(result)


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.rs", "#[derive(Debug)]\nstruct A;\n"),
        ("a.md", "Use `# noqa` sparingly.\n"),
        ("my-ruff.toml", ""),
    ],
)
def test_does_not_list_ordinary_changes(
    repo: TemporaryRepo, name: str, content: str
) -> None:
    repo.write(name, content)
    assert_silent(repo.finish())


def test_lists_new_suppressions_once_without_blocking(repo: TemporaryRepo) -> None:
    repo.write("a.py", "import os  # noqa\n")
    result = repo.finish()
    assert result.returncode == 0
    assert "a.py: # noqa" in read_notice(result)
    assert_silent(repo.finish())
