from __future__ import annotations

import os
import subprocess
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

RENAMED = "R"
ADDED = "A"


class CheckSkipped(Exception):
    pass


class BranchPointError(CheckSkipped):
    pass


@dataclass(frozen=True)
class Change:
    path: str
    old_path: str | None


@dataclass(frozen=True)
class Problem:
    file: str
    rule: str
    subject: str
    line: int
    message: str

    @property
    def identity(self) -> tuple[str, str, str]:
        return (self.file, self.rule, self.subject)


Check = Callable[[Path, "list[str]"], "list[Problem]"]


def find_root(cwd: str) -> Path:
    result = _run_git(Path(cwd), "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def find_branch_point(root: Path, base_branch: str) -> str:
    for base in (f"origin/{base_branch}", base_branch):
        result = _run_git(root, "merge-base", base, "HEAD", check=False)
        if result.returncode == 0:
            return result.stdout.strip()
    raise BranchPointError(f"no commit shared with {base_branch!r}")


def find_new_problems(
    root: Path, branch_point: str, changes: list[Change], check: Check
) -> list[Problem]:
    current = check(root, [change.path for change in changes])
    if not current:
        return []
    previous = _check_old_files(root, branch_point, changes, check)
    return _subtract_problems(current, previous)


def list_changes(root: Path, branch_point: str) -> list[Change]:
    diff = _run_git(
        root, "diff", "--name-status", "-z", "-M", "--diff-filter=d", branch_point
    )
    others = _run_git(root, "ls-files", "--others", "--exclude-standard", "-z")
    tracked = list(_parse_changes(_split_fields(diff.stdout)))
    untracked = [Change(path, None) for path in _split_fields(others.stdout)]
    return [change for change in tracked + untracked if (root / change.path).is_file()]


@contextmanager
def extract_files(root: Path, commit: str, paths: list[str]) -> Iterator[Path]:
    with TemporaryDirectory(prefix="coding-standards-") as folder:
        tree = Path(folder).resolve() / "tree"
        tree.mkdir()
        index = {"GIT_INDEX_FILE": str(tree.with_name("index"))}
        _run_git(root, "read-tree", commit, env=index)
        checkout = ("checkout-index", f"--prefix={tree}/", "-z", "--stdin")
        _run_git(root, *checkout, env=index, input="\0".join(paths))
        yield tree


def _run_git(root: Path, *args: str, env=None, check=True, **options):
    return subprocess.run(
        ["git", *args],
        cwd=root,
        env={**os.environ, **(env or {})},
        check=check,
        capture_output=True,
        text=True,
        **options,
    )


def _check_old_files(
    root: Path, branch_point: str, changes: list[Change], check: Check
) -> list[Problem]:
    new_names = {change.old_path: change.path for change in changes if change.old_path}
    paths = list(new_names)
    with extract_files(root, branch_point, paths) as folder:
        problems = check(folder, paths)
    return [replace(p, file=new_names.get(p.file, p.file)) for p in problems]


def _subtract_problems(
    current: list[Problem], previous: list[Problem]
) -> list[Problem]:
    remaining = Counter(problem.identity for problem in previous)
    new_problems = []
    for problem in current:
        if remaining[problem.identity] == 0:
            new_problems.append(problem)
        else:
            remaining[problem.identity] -= 1
    return new_problems


def _split_fields(output: str) -> list[str]:
    return output.split("\0")[:-1]


def _parse_changes(fields: list[str]) -> Iterator[Change]:
    remaining = iter(fields)
    for status in remaining:
        old_path = next(remaining)
        path = next(remaining) if status.startswith(RENAMED) else old_path
        yield Change(path, None if status == ADDED else old_path)
