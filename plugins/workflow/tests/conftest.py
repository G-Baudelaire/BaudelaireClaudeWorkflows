import fcntl
import subprocess
from pathlib import Path

import pytest

from plugins.workflow.tests.samples import LOCK, OLD, OLD_TOKEN, UNTYPED
from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo

CACHE = Path.home() / ".cache" / "coding-standards-tests"


@pytest.fixture
def repo(tmp_path: Path, plugin_data: Path) -> TemporaryRepo:
    repo = TemporaryRepo(tmp_path / "repo", plugin_data)
    repo.write("old.py", OLD)
    repo.write("old.json", '{"a": {"b": 1}}\n')
    repo.write("old.env", OLD_TOKEN)
    repo.write("old/uv.lock", LOCK.format(version="2.10"))
    repo.write("untyped.py", UNTYPED.format(name="old"))
    repo.write("tsconfig.json", "{}\n")
    repo.link_packages(plugin_data / "tools" / "python")
    repo.start_branch()
    return repo


@pytest.fixture(scope="session")
def plugin_data() -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _ = subprocess.run([HOOKS / "install-tools.sh", CACHE / "tools"], check=True)
    return CACHE
