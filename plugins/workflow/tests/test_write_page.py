from pathlib import Path

from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_explains_the_config(repo: TemporaryRepo) -> None:
    settings = "base=main\nquick_checks='a <b> && c | d'\nleft_out='deploy: x'\n"
    _ = repo.config.write_text(settings)
    text = Path(repo.write_page().stdout.strip()).read_text()
    assert "<li><code>a &lt;b&gt; &amp;&amp; c | d</code></li>" in text
    assert "<li>deploy: x</li>" in text
    assert "<p>None</p>" in text
    assert "<li>Class names should be nouns.</li>" in text
    assert ".html" not in repo.list_untracked()


def test_rejects_a_broken_config(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("quick_checks='it's broken\n")
    assert repo.write_page().returncode != 0


def test_suggests_files_not_banned_yet(repo: TemporaryRepo) -> None:
    _ = repo.write_settings_over({"permissions": {"deny": ["Read(/.env)"]}})
    _ = repo.config.write_text("base=main\nsecret_files='.env\nconfig/a.key'\n")
    text = Path(repo.write_page().stdout.strip()).read_text()
    suggested = text.split("Suggested, not banned yet")[1]
    assert "Read(/config/a.key)" in suggested
    assert "Read(/.env)" not in suggested
    assert "Read(/.env)" in text


def test_says_that_types_are_always_checked(repo: TemporaryRepo) -> None:
    repo.configure("basedpyright")
    text = Path(repo.write_page().stdout.strip()).read_text()
    assert "Missing type hints on new Python and TypeScript functions" in text
    assert "even when the team checks types too" in text


def test_says_that_subagents_are_checked(repo: TemporaryRepo) -> None:
    text = Path(repo.write_page().stdout.strip()).read_text()
    assert "A subagent that changed code must pass the same checks" in text


def test_writes_no_page_when_the_config_uses_an_old_name(repo: TemporaryRepo) -> None:
    repo.configure_old_name()
    result = repo.write_page()
    assert result.returncode == 1
    assert "run /workflow:setup" in result.stderr
    assert not (repo.config.parent / "workflow.html").exists()


def test_says_what_runs_and_what_blocks_a_push(repo: TemporaryRepo) -> None:
    repo.configure("make lint", team_pipeline="make ci")
    text = Path(repo.write_page().stdout.strip()).read_text()
    finish, _, push = text.partition("Before Claude pushes")
    assert "can't run" in finish
    assert "blocked while any of these fail or can't run" in push
    assert "only when there is no team pipeline" in push


def test_names_both_settings(repo: TemporaryRepo) -> None:
    repo.configure("make lint", team_pipeline="make ci")
    text = Path(repo.write_page().stdout.strip()).read_text()
    quick, _, pipeline = text.partition("<code>team_pipeline</code>")
    assert "<code>make lint</code>" in quick.split("<code>quick_checks</code>")[1]
    assert "<code>make ci</code>" in pipeline


def test_shows_the_install_command(repo: TemporaryRepo) -> None:
    repo.configure_install("npm ci && echo <done>")
    text = Path(repo.write_page().stdout.strip()).read_text()
    install = text.split("<code>install_command</code>")[1]
    assert "<li><code>npm ci &amp;&amp; echo &lt;done&gt;</code></li>" in install


def test_says_that_only_passing_work_is_merged(repo: TemporaryRepo) -> None:
    text = Path(repo.write_page().stdout.strip()).read_text()
    assert "Work that fails is not merged" in text
