from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

STANDARDS = Path(__file__).resolve().parents[1] / "standards"
PYTHON_VERSION = "3.14"


def install_tools(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    _install_node_tools(folder)
    _install_python_tools(folder)


def find_tool(name: str) -> Path | None:
    folder = Path(os.environ.get("CLAUDE_PLUGIN_DATA", "")) / "tools"
    for path in (folder / "node_modules/.bin" / name, folder / "python/bin" / name):
        if path.is_file():
            return path
    return None


def _install_node_tools(folder: Path) -> None:
    shutil.copy(STANDARDS / "tools/package.json", folder)
    command = ["npm", "install", "--no-audit", "--no-fund", "--silent"]
    subprocess.run(command, cwd=folder, check=True)


def _install_python_tools(folder: Path) -> None:
    python = folder / "python"
    requirements = STANDARDS / "tools/requirements.txt"
    venv = ["uv", "venv", "-q", "--clear", "--python", PYTHON_VERSION, python]
    install = ["uv", "pip", "install", "-q", "--python", python, "-r", requirements]
    first_run = [python / "bin/uncomment", "--version"]
    for command in (venv, install, first_run):
        subprocess.run(command, check=True)


if __name__ == "__main__":
    install_tools(Path(sys.argv[1]))
