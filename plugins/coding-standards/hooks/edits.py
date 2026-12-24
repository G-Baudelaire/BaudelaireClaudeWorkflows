from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial

from comparison import (
    Change,
    CheckSkipped,
    Problem,
    find_branch_point,
    find_new_problems,
    list_changes,
)
from config import Config
from linters import LINTERS, Linter, check_with_team_linter
from projects import EditedFile, find_edited_file


@dataclass
class Findings:
    failures: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def handle_edit(event: dict, config: Config) -> dict:
    edited = find_edited_file(event, config)
    if edited is None:
        return {}
    return _build_output(_run_checks(_list_checks(edited, config)))


def _list_checks(edited: EditedFile, config: Config) -> list[Callable[[], list[str]]]:
    project = edited.project
    checks = [
        partial(_check_with_linter, edited, config, linter)
        for linter in LINTERS
        if project.language in linter.languages
    ]
    if project.lint and "{files}" in project.lint:
        checks.append(partial(_check_with_team, edited))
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


def _check_with_linter(edited: EditedFile, config: Config, linter: Linter) -> list[str]:
    root = edited.root
    branch_point = find_branch_point(root, config.base_branch)
    changes = _select_change(list_changes(root, branch_point), edited.path)
    problems = find_new_problems(root, branch_point, changes, linter.check_files)
    return [_describe_problem(problem) for problem in problems]


def _check_with_team(edited: EditedFile) -> list[str]:
    failure = check_with_team_linter(edited.root, edited.project, edited.path)
    return [failure] if failure else []


def _select_change(changes: list[Change], path: str) -> list[Change]:
    return [change for change in changes if change.path == path]


def _describe_problem(problem: Problem) -> str:
    return f"{problem.file}:{problem.line} {problem.message}"
