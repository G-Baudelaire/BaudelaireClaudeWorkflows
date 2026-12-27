import os
import subprocess
from pathlib import Path

from plugins.workflow.tests.temporary_repo import HOOKS


def test_installs_once(plugin_data: Path) -> None:
    command = [HOOKS / "install-tools.sh", plugin_data / "tools"]
    output = subprocess.check_output(command, text=True)
    assert output == "Tools already installed\n"


def test_does_not_mark_tools_installed_after_a_failure(tmp_path: Path) -> None:
    folder = tmp_path / "python" / "bin"
    folder.mkdir(parents=True)
    for name in ["npm", "uv", "shasum", "uncomment"]:
        _ = (folder / name).write_text("#!/bin/sh\necho fake\n")
        (folder / name).chmod(0o755)
    environment = {**os.environ, "PATH": f"{folder}:{os.environ['PATH']}"}
    command = ["sh", HOOKS / "install-tools.sh", tmp_path]
    assert subprocess.run(command, check=False, env=environment).returncode != 0
    assert not (tmp_path / "version").exists()
