import subprocess
from pathlib import Path

import pytest

from plugins.workflow.tests.temporary_repo import HOOKS, SETUP, TemporaryRepo

SHARED = [
    "agent-state",
    "changes",
    "common",
    "problems",
    "saved-result",
    "team-checks",
]


@pytest.mark.parametrize("name", SHARED)
def test_loading_a_shared_file_has_no_effect(repo: TemporaryRepo, name: str) -> None:
    _ = repo.config.write_text("echo ran the config\n")
    folder = repo.path.resolve() / "old"
    script = '. "$0"; cat; pwd -P; echo "${changed-no changes}"'
    environment = {**repo.env, "CODING_STANDARDS": "off"}
    command = ["sh", "-c", script, HOOKS / f"{name}.sh"]
    output = subprocess.check_output(
        command, input='{"cwd": "/"}\n', cwd=folder, env=environment, text=True
    )
    assert output == f'{{"cwd": "/"}}\n{folder}\nno changes\n'


def test_a_worktree_uses_the_main_checkouts_config(
    repo: TemporaryRepo, tmp_path: Path
) -> None:
    repo.configure("echo from main; exit 1")
    repo.git("worktree", "add", "-q", "-b", "ticket", str(tmp_path / "ticket"))
    repo.path = tmp_path / "ticket"
    repo.write("a.md", "a\n")
    assert "from main" in repo.run_quick_checks().stderr


@pytest.mark.parametrize("script", ["try-checks", "write-page", "write-settings"])
def test_setup_scripts_need_a_config(repo: TemporaryRepo, script: str) -> None:
    repo.config.unlink()
    result = repo.run("sh", SETUP / f"{script}.sh")
    assert result.returncode == 1
    assert "There is no .claude.local/checks.sh" in result.stderr
