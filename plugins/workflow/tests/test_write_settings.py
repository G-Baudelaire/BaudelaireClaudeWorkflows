from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo

EXISTING = {"allow": ["Bash(ls *)"], "deny": ["Read(/.env)"]}
ALLOWED = ["Edit(/**)", "Skill(workflow:code-review)"]
MERGE_CHECK = f'Bash(sh "{HOOKS}/check-merge.sh" *)'
OLD_MERGE_CHECK = 'Bash(sh "/plugins/workflow/1.0.0/hooks/check-merge.sh" *)'


def test_keeps_existing_settings(repo: TemporaryRepo) -> None:
    settings = repo.write_settings_over({"model": "opus", "permissions": EXISTING})
    assert settings["model"] == "opus"
    assert settings["permissions"]["deny"] == ["Read(/.env)"]
    assert settings["permissions"]["allow"] == ["Bash(ls *)", *ALLOWED, MERGE_CHECK]


def test_replaces_the_merge_check_of_an_older_version(repo: TemporaryRepo) -> None:
    old = {"permissions": {"allow": [OLD_MERGE_CHECK, "Bash(ls *)"]}}
    settings = repo.write_settings_over(old)
    assert settings["permissions"]["allow"] == ["Bash(ls *)", *ALLOWED, MERGE_CHECK]


def test_allows_only_simple_team_checks(repo: TemporaryRepo) -> None:
    repo.configure("make lint", "jest $changed", "a && b", team_pipeline="make lint")
    settings = repo.write_settings_over(repo.write_settings_over({}))
    allowed = [*ALLOWED, "Bash(make lint)", "Bash(jest *)", MERGE_CHECK]
    assert settings["permissions"]["allow"] == allowed
    assert settings["permissions"]["ask"] == ["Edit(/.claude.local/checks.sh)"]
    assert list(settings["permissions"]) == ["allow", "ask"]
    assert settings["attribution"]["commit"] == ""
    assert "settings" not in repo.list_untracked()


def test_hides_the_private_folder_once(repo: TemporaryRepo) -> None:
    repo.write(".git/info/exclude", "")
    _ = repo.write_settings()
    _ = repo.write_settings()
    exclude = (repo.path / ".git" / "info" / "exclude").read_text()
    assert exclude.count("/.claude.local/\n") == 1
    assert ".claude.local" not in repo.list_untracked()


def test_hides_the_private_folder_when_the_team_tracks_settings(
    repo: TemporaryRepo,
) -> None:
    repo.write(".git/info/exclude", "")
    repo.write(".claude/settings.local.json", "{}")
    repo.git("add", "-f", ".claude")
    _ = repo.write_settings()
    assert ".claude.local" not in repo.list_untracked()


def test_leaves_tracked_settings_alone(repo: TemporaryRepo) -> None:
    repo.write(".claude/settings.local.json", "{}")
    repo.git("add", "-f", ".claude")
    assert "the team tracks" in repo.write_settings().stdout
    assert repo.settings.read_text() == "{}"


def test_leaves_broken_settings_alone(repo: TemporaryRepo) -> None:
    repo.write(".claude/settings.local.json", "{broken")
    assert repo.write_settings().returncode != 0
    assert repo.settings.read_text() == "{broken"


def test_writes_nothing_when_the_config_uses_an_old_name(repo: TemporaryRepo) -> None:
    repo.configure_old_name()
    result = repo.write_settings()
    assert result.returncode == 1
    assert "run /workflow:setup" in result.stderr
    assert not repo.settings.exists()


def test_allows_a_simple_install_command(repo: TemporaryRepo) -> None:
    repo.configure_install("uv sync --locked")
    settings = repo.write_settings_over({})
    assert "Bash(uv sync --locked)" in settings["permissions"]["allow"]


def test_asks_before_a_compound_install_command(repo: TemporaryRepo) -> None:
    repo.configure_install("npm ci && uv sync --locked")
    settings = repo.write_settings_over({})
    assert settings["permissions"]["allow"] == [*ALLOWED, MERGE_CHECK]
