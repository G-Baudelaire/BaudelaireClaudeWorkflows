import fcntl
import shutil
import subprocess
from pathlib import Path

import pytest

from plugins.workflow.tests.samples import LOCK, OLD, OLD_TOKEN, UNTYPED
from plugins.workflow.tests.temporary_repo import HOOKS, TemporaryRepo

CACHE = Path.home() / ".cache" / "coding-standards-tests"


@pytest.fixture
def repo(tmp_path: Path, prepared_repo: Path, plugin_data: Path) -> TemporaryRepo:
    path = shutil.copytree(prepared_repo, tmp_path / "repo", symlinks=True)
    return TemporaryRepo(path, plugin_data)


@pytest.fixture
def small_repo(repo: TemporaryRepo) -> TemporaryRepo:
    (repo.path / "old.py").unlink()
    return repo


@pytest.fixture(scope="session")
def prepared_repo(tmp_path_factory: pytest.TempPathFactory, plugin_data: Path) -> Path:
    repo = TemporaryRepo(tmp_path_factory.mktemp("prepared") / "repo", plugin_data)
    repo.write("old.py", OLD)
    repo.write("old.json", '{"a": {"b": 1}}\n')
    repo.write("old.env", OLD_TOKEN)
    repo.write("old/uv.lock", LOCK.format(version="2.10"))
    repo.write("untyped.py", UNTYPED.format(name="old"))
    repo.write("tsconfig.json", "{}\n")
    repo.link_packages(plugin_data / "tools" / "python")
    repo.start_branch()
    return repo.path


@pytest.fixture(scope="session")
def plugin_data() -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    with (CACHE / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        _ = subprocess.run([HOOKS / "install-tools.sh", CACHE / "tools"], check=True)
    return CACHE
