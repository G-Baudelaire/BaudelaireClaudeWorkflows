from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_tries_each_check_once(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure("true", "echo bad; exit 1", "no-such-tool", team_pipeline="true")
    output = repo.try_checks().stdout
    assert output.count("PASSED") == 1
    assert "s: echo bad; exit 1\n    bad\n" in output
    assert "COULD NOT RUN" in output


def test_stops_when_a_check_edits_files(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure('test -n "$changed" && echo >> old.py', "echo next")
    output = repo.try_checks().stdout
    assert "STOPPED: that command changed files:\n M old.py" in output
    assert "echo next" not in output


def test_warns_that_python_changes_cannot_be_pushed(repo: TemporaryRepo) -> None:
    (repo.path / ".venv").unlink()
    output = repo.try_checks().stdout
    assert "Claude won't be able to push Python changes: there is no .venv" in output
    assert "TypeScript" not in output


def test_warns_when_typescript_packages_are_missing(repo: TemporaryRepo) -> None:
    repo.write("a.ts", "console.log();\n")
    repo.commit()
    (repo.path / "node_modules").rmdir()
    output = repo.try_checks().stdout
    assert "push TypeScript changes: there is no node_modules" in output
    assert "Python" not in output


def test_warns_when_typescript_has_no_config(repo: TemporaryRepo) -> None:
    repo.write("web/a.ts", "console.log();\n")
    (repo.path / "tsconfig.json").unlink()
    repo.commit()
    output = repo.try_checks().stdout
    assert "push TypeScript changes: there is no tsconfig.json" in output


def test_accepts_typescript_packages_beside_a_nested_config(
    repo: TemporaryRepo,
) -> None:
    repo.write("web/a.ts", "console.log();\n")
    repo.write("web/tsconfig.json", "{}\n")
    repo.commit()
    _ = (repo.path / "node_modules").rename(repo.path / "web" / "node_modules")
    assert "TypeScript" not in repo.try_checks().stdout


def test_tries_nothing_on_another_branch(repo: TemporaryRepo) -> None:
    repo.configure("true")
    repo.write("a.md", "a\n")
    repo.commit()
    result = repo.try_checks()
    assert result.returncode == 1
    assert result.stdout == "Not tried: main is not checked out.\n"


def test_tries_nothing_with_uncommitted_changes(repo: TemporaryRepo) -> None:
    repo.configure("true")
    repo.git("checkout", "-q", "main")
    repo.write("a.md", "a\n")
    result = repo.try_checks()
    assert result.returncode == 1
    assert result.stdout == "Not tried: there are uncommitted changes.\n"


def test_tries_nothing_when_the_config_uses_an_old_name(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure_old_name()
    result = repo.try_checks()
    assert result.returncode == 1
    assert "run /workflow:setup" in result.stderr


def test_tries_the_install_in_a_new_worktree(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure_install("cat old.py && pwd && touch ignored.py && exit 1")
    output = repo.try_checks().stdout
    assert "In a new worktree:\nFAILED in " in output
    assert f"    {repo.config.parent.resolve()}/worktree." in output
    assert not (repo.path / "ignored.py").exists()


def test_removes_the_worktree_after_trying_the_install(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure_install("touch new.txt")
    assert "PASSED in " in repo.try_checks().stdout
    assert repo.count_worktrees() == 1
    assert [path.name for path in repo.config.parent.iterdir()] == ["checks.sh"]


def test_says_when_the_install_changes_files(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.configure_install("echo >> old.py")
    output = repo.try_checks().stdout
    assert "STOPPED: that command changed files:\n M old.py" in output
    assert repo.list_untracked() == ""


def test_installs_nothing_when_the_setting_is_left_out(repo: TemporaryRepo) -> None:
    repo.git("checkout", "-q", "main")
    repo.env["install_command"] = "echo inherited"
    assert repo.try_checks().stdout == ""
