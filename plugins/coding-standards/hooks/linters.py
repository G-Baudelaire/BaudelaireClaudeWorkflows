from __future__ import annotations

import json
import re
import shlex
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from comparison import CheckSkipped, Problem
from config import Language, Project
from tools import STANDARDS, find_tool

TIMEOUT_SECONDS = 15
OUTPUT_LIMIT = 4000
COULD_NOT_RUN = (126, 127)
NAMED_IN_MESSAGE = ("CFQ001", "eslint(max-lines-per-function)")
FLAKE8_FORMAT = "%(path)s\t%(row)d\t%(code)s\t%(text)s"
JSON_LAYOUT = "Put every key and list item on its own line, indented by 2 spaces."


@dataclass(frozen=True)
class Linter:
    languages: tuple[Language, ...]
    command: tuple[str, ...]
    parse: Callable[[str, Path], Iterator[Problem]]

    def check_files(self, folder: Path, files: list[str]) -> list[Problem]:
        if not files:
            return []
        command = [_locate(self.command[0]), *self.command[1:], *files]
        result = run_command(command, folder)
        problems = self._read_problems(result.stdout, folder)
        if result.returncode > 1 or (result.returncode == 1 and not problems):
            raise CheckSkipped(f"{self.command[0]} crashed: {_shorten(result.stderr)}")
        return problems

    def _read_problems(self, output: str, folder: Path) -> list[Problem]:
        try:
            return list(self.parse(output, folder))
        except (KeyError, ValueError) as error:
            raise CheckSkipped(f"{self.command[0]}: unreadable output") from error


def check_with_team_linter(root: Path, project: Project, path: str) -> str | None:
    folder = root / project.path
    file = shlex.quote(str((root / path).relative_to(folder.resolve())))
    command = project.lint.replace("{files}", file)
    result = run_command(command, folder, shell=True)
    if result.returncode in COULD_NOT_RUN or result.returncode < 0:
        raise CheckSkipped(f"{command}: {_shorten(result.stderr)}")
    if result.returncode == 0:
        return None
    return f"`{command}` failed:\n{_shorten(result.stdout + result.stderr)}"


def run_command(command, folder: Path, **options) -> subprocess.CompletedProcess:
    options.update(cwd=folder, timeout=TIMEOUT_SECONDS, stdin=subprocess.DEVNULL)
    try:
        return subprocess.run(
            command, check=False, capture_output=True, text=True, **options
        )
    except subprocess.TimeoutExpired as error:
        name = Path(command if isinstance(command, str) else command[0]).name
        raise CheckSkipped(f"{name} took over {TIMEOUT_SECONDS} seconds") from error


def _locate(name: str) -> str:
    path = find_tool(name)
    if path is None:
        raise CheckSkipped(f"{name} is not installed")
    return str(path)


def _shorten(text: str) -> str:
    return text.strip()[-OUTPUT_LIMIT:]


def _parse_ruff(output: str, folder: Path) -> Iterator[Problem]:
    for item in json.loads(output):
        file = str(Path(item["filename"]).relative_to(folder))
        rule = item["code"] or item["name"]
        line = item["location"]["row"]
        yield _build_problem(folder, file, rule, line, item["message"])


def _parse_flake8(output: str, folder: Path) -> Iterator[Problem]:
    for row in output.splitlines():
        file, line, rule, message = row.split("\t")
        yield _build_problem(folder, file, rule, int(line), message)


def _parse_oxlint(output: str, folder: Path) -> Iterator[Problem]:
    for item in json.loads(output)["diagnostics"]:
        line = item["labels"][0]["span"]["line"] if item["labels"] else 1
        rule = item.get("code", "syntax")
        yield _build_problem(folder, item["filename"], rule, line, item["message"])


def _parse_uncomment(output: str, folder: Path) -> Iterator[Problem]:
    for item in map(json.loads, output.splitlines()):
        if item["verdict"] == "remove" or item.get("reason") == "keep_marker":
            text = item["text"].strip()
            message = f"Remove this comment: {text}"
            yield Problem(item["path"], "no-comments", text, item["line"], message)


def _parse_biome(output: str, folder: Path) -> Iterator[Problem]:
    for item in json.loads(output)["diagnostics"]:
        rule = item["category"]
        line = max(item["location"]["start"]["line"], 1)
        message = JSON_LAYOUT if rule == "format" else item["message"]
        yield Problem(item["location"]["path"], rule, message, line, message)


def _build_problem(
    folder: Path, file: str, rule: str, line: int, message: str
) -> Problem:
    subject = re.sub(r"\d+", "", message)
    if rule not in NAMED_IN_MESSAGE:
        subject += _read_line(folder / file, line)
    return Problem(file, rule, subject, line, message)


def _read_line(path: Path, number: int) -> str:
    lines = path.read_text().splitlines()
    return lines[number - 1].strip() if number <= len(lines) else ""


LINTERS = (
    Linter(
        (Language.PYTHON,),
        (
            "ruff",
            "check",
            "--no-cache",
            f"--config={STANDARDS}/python/ruff.toml",
            "--output-format=json",
        ),
        _parse_ruff,
    ),
    Linter(
        (Language.PYTHON,),
        (
            "flake8",
            f"--config={STANDARDS}/python/flake8.ini",
            f"--format={FLAKE8_FORMAT}",
        ),
        _parse_flake8,
    ),
    Linter(
        (Language.TYPESCRIPT,),
        ("oxlint", f"--config={STANDARDS}/typescript/oxlintrc.json", "--format=json"),
        _parse_oxlint,
    ),
    Linter(
        (Language.PYTHON, Language.RUST, Language.TYPESCRIPT),
        ("uncomment", "scan", f"--config={STANDARDS}/uncomment.toml"),
        _parse_uncomment,
    ),
    Linter(
        (Language.JSON,),
        ("biome", "format", f"--config-path={STANDARDS}/json", "--reporter=json"),
        _parse_biome,
    ),
)
