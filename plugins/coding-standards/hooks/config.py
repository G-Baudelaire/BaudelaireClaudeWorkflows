from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

CONFIG_NAME = "coding-standards.json"


class Language(str, Enum):
    JSON = "json"
    PYTHON = "python"
    RUST = "rust"
    TYPESCRIPT = "typescript"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Project:
    path: str
    language: Language
    lint: str | None = None
    types: str | None = None
    test: str | None = None


@dataclass(frozen=True)
class Config:
    base_branch: str
    projects: tuple[Project, ...]
    push: tuple[str, ...] = ()


def find_config(cwd: str) -> Path | None:
    command = ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"]
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        return None
    path = Path(result.stdout.strip()) / CONFIG_NAME
    return path if path.is_file() else None


def load_config(path: Path) -> Config:
    try:
        return parse_config(json.loads(path.read_text()))
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ConfigError(str(error)) from error


def parse_config(data: dict) -> Config:
    projects = tuple(parse_project(project) for project in data.pop("projects"))
    push = tuple(data.pop("push", ()))
    return Config(projects=projects, push=push, **data)


def parse_project(data: dict) -> Project:
    language = Language(data.pop("language"))
    return Project(language=language, **data)
