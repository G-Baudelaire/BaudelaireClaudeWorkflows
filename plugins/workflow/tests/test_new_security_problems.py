from pathlib import Path

from results import assert_silent, read_notice
from samples import LOCK, NEW_TOKEN, OLD_TOKEN
from temporary_repo import TemporaryRepo


def test_reports_only_new_secrets(repo: TemporaryRepo) -> None:
    repo.write("old.env", OLD_TOKEN + "\nb=1\n")
    assert_silent(repo.finish())
    repo.write("a file.yaml", NEW_TOKEN)
    result = repo.finish()
    assert result.returncode == 2
    assert "a file.yaml: Remove this secret: github-pat" in result.stderr
    assert "old.env" not in result.stderr
    assert NEW_TOKEN not in result.stderr


def test_reports_only_new_vulnerabilities(repo: TemporaryRepo) -> None:
    repo.write("old/uv.lock", LOCK.format(version="2.10.0") + "\n")
    assert_silent(repo.finish())
    repo.write("new/uv.lock", LOCK.format(version="2.10"))
    result = repo.finish()
    assert result.returncode == 2
    assert "new/uv.lock: Vulnerable dependency: jinja2 PYSEC-" in result.stderr
    assert "old/uv.lock" not in result.stderr


def test_reports_missing_tools_without_blocking(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.env["CLAUDE_PLUGIN_DATA"] = str(tmp_path)
    repo.write("a.yaml", NEW_TOKEN)
    result = repo.finish()
    assert result.returncode == 0
    notice = read_notice(result)
    assert "gitleaks could not run" in notice
    assert "osv-scanner could not run" in notice
