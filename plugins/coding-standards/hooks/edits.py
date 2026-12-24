from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from comparison import (
    Change,
    CheckSkipped,
    Problem,
    find_branch_point,
    find_new_problems,
    find_root,
    list_changes,
)
from config import Config, Language, Project
from linters import LINTERS, check_with_team_linter

EXTENSIONS = {
    ".cts": Language.TYPESCRIPT,
    ".json": Language.JSON,
    ".mts": Language.TYPESCRIPT,
    ".py": Language.PYTHON,
    ".pyi": Language.PYTHON,
    ".rs": Language.RUST,
    ".ts": Language.TYPESCRIPT,
    ".tsx": Language.TYPESCRIPT,
}


@dataclass
class Findings:
    failures: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def handle_edit(event: dict, config: Config) -> dict:
    root = find_root(event["cwd"])
    file = Path(event["tool_input"]["file_path"]).resolve()
    if root not in file.parents:
        return {}
    path = str(file.relative_to(root))
    project = find_project(config, path)
    if project is None:
        return {}
    return _build_output(_run_checks(_list_checks(root, config, project, path)))


def find_project(config: Config, path: str) -> Project | None:
    language = EXTENSIONS.get(Path(path).suffix)
    parents = [str(parent) for parent in Path(path).parents]
    matches = [
        project
        for project in config.projects
        if project.language == language and str(Path(project.path)) in parents
    ]
    return max(matches, key=lambda p: len(Path(p.path).parts), default=None)


def _list_checks(
    root: Path, config: Config, project: Project, path: str
) -> list[Callable[[], list[str]]]:
    checks = [
        partial(_check_with_linter, root, config, path, linter)
        for linter in LINTERS
        if project.language in linter.languages
    ]
    if project.lint and "{files}" in project.lint:
        checks.append(partial(_check_with_team, root, project, path))
    return checks


def _run_checks(checks: list) -> Findings:
    findings = Findings()
    with ThreadPoolExecutor() as pool:
        for result in pool.map(_run_check, checks):
            findings.failures += result.failures
            findings.skipped += result.skipped
    return findings


def _build_output(findings: Findings) -> dict:
    output = {}
    if findings.failures:
        output["decision"] = "block"
        output["reason"] = "Fix these problems:\n" + "\n".join(findings.failures)
    if findings.skipped:
        skipped = "; ".join(dict.fromkeys(findings.skipped))
        output["systemMessage"] = f"coding-standards checks skipped: {skipped}"
    return output


def _run_check(check: Callable[[], list[str]]) -> Findings:
    try:
        return Findings(failures=check())
    except CheckSkipped as error:
        return Findings(skipped=[str(error)])


def _check_with_linter(root: Path, config: Config, path: str, linter) -> list[str]:
    branch_point = find_branch_point(root, config.base_branch)
    changes = _select_change(list_changes(root, branch_point), path)
    problems = find_new_problems(root, branch_point, changes, linter.check_files)
    return [_describe_problem(problem) for problem in problems]


def _check_with_team(root: Path, project: Project, path: str) -> list[str]:
    failure = check_with_team_linter(root, project, path)
    return [failure] if failure else []


def _select_change(changes: list[Change], path: str) -> list[Change]:
    return [change for change in changes if change.path == path]


def _describe_problem(problem: Problem) -> str:
    return f"{problem.file}:{problem.line} {problem.message}"
