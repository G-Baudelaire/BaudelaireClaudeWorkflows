import subprocess

import pytest

from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo

SHARED = ["changes", "common", "problems", "saved-result", "team-checks"]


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
