from pathlib import Path

from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_explains_the_config(repo: TemporaryRepo) -> None:
    settings = "base=main\nchecks='a <b> && c | d'\nleft_out='deploy: x'\n"
    _ = repo.config.write_text(settings)
    text = Path(repo.write_page().stdout.strip()).read_text()
    assert "<li><code>a &lt;b&gt; &amp;&amp; c | d</code></li>" in text
    assert "<li>deploy: x</li>" in text
    assert "<p>None</p>" in text
    assert "<li>Class names should be nouns.</li>" in text
    assert ".html" not in repo.list_untracked()


def test_rejects_a_broken_config(repo: TemporaryRepo) -> None:
    _ = repo.config.write_text("checks='it's broken\n")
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
