import pytest

from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_finds_every_changed_file_that_git_does_not_ignore(repo: TemporaryRepo) -> None:
    repo.write("committed.py", "a = 1\n")
    repo.commit()
    repo.write("a file.py", "a = 1\n")
    repo.write("ignored.py", "a = 1\n")
    repo.write("old.py", "a = 1\n")
    repo.delete("old.json")
    assert repo.list_changed().splitlines() == ["committed.py", "old.py", "a file.py"]


@pytest.mark.parametrize(
    "name, content, listed",
    [
        ("a.py", "import os  # noqa\n", "a.py: # noqa"),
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
def test_lists_silenced_checks(
    repo: TemporaryRepo, name: str, content: str, listed: str
) -> None:
    repo.write(name, content)
    assert listed in repo.list_silenced()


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
    assert name in repo.list_changed()
    assert repo.list_silenced() == ""


def test_leaves_out_other_agents_worktrees(repo: TemporaryRepo) -> None:
    _ = repo.add_worktree(repo.path / ".claude" / "worktrees" / "other")
    assert repo.list_changed() == ""
