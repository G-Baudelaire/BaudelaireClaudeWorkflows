from plugins.workflow.tests.samples import LOCK, NEW_TOKEN, OLD_TOKEN
from plugins.workflow.tests.temporary_repo import TemporaryRepo


def test_reports_only_new_secrets(repo: TemporaryRepo) -> None:
    repo.write("old.env", OLD_TOKEN + "\nb=1\n")
    repo.write("a file.yaml", NEW_TOKEN)
    problems = repo.check_security("old.env", "a file.yaml").stdout
    assert problems == "a file.yaml: Remove this secret: github-pat\n"


def test_reports_only_new_vulnerabilities(repo: TemporaryRepo) -> None:
    repo.write("old/uv.lock", LOCK.format(version="2.10.0") + "\n")
    repo.write("new/uv.lock", LOCK.format(version="2.10"))
    problems = repo.check_security("old/uv.lock", "new/uv.lock").stdout
    assert "new/uv.lock: Vulnerable dependency: jinja2 PYSEC-" in problems
    assert "old/uv.lock" not in problems


def test_reports_missing_tools_without_blocking(repo: TemporaryRepo) -> None:
    repo.remove_tools()
    repo.write("a.yaml", NEW_TOKEN)
    result = repo.check_security("a.yaml")
    assert result.stdout == ""
    assert "gitleaks could not run" in result.stderr
    assert "osv-scanner could not run" in result.stderr
