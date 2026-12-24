from __future__ import annotations

import json
import re
from fnmatch import fnmatch
from pathlib import Path

SETTINGS_FILES = (
    ".clippy.toml",
    ".eslintignore",
    ".eslintrc*",
    ".flake8",
    ".mypy.ini",
    ".oxlintrc.json*",
    ".pre-commit-config.yaml",
    ".prettierignore",
    ".prettierrc*",
    ".pylintrc",
    ".ruff.toml",
    ".rustfmt.toml",
    "biome.json*",
    "clippy.toml",
    "eslint.config.*",
    "mypy.ini",
    "prettier.config.*",
    "pylintrc",
    "pyrightconfig.json",
    "ruff.toml",
    "rustfmt.toml",
    "tsconfig*.json",
)
SECTIONS = {
    "Cargo.toml": r"(workspace\.)?lints",
    "pyproject.toml": r"tool\.(basedpyright|black|flake8|isort|mypy|pylint|pyright|ruff)",
    "setup.cfg": r"(flake8|isort|mypy|pycodestyle|pylint)",
    "tox.ini": r"(flake8|isort|mypy|pycodestyle|pylint)",
}
PACKAGE_KEYS = ("eslintConfig", "eslintIgnore", "lint-staged", "prettier")


def changes_linter_settings(path: str, before: str, after: str) -> bool:
    return extract_settings(path, before) != extract_settings(path, after)


def extract_settings(path: str, text: str) -> str:
    name = Path(path).name
    if any(fnmatch(name, pattern) for pattern in SETTINGS_FILES):
        return text
    if name == "package.json":
        return _extract_package_keys(text)
    return _extract_sections(SECTIONS[name], text) if name in SECTIONS else ""


def _extract_package_keys(text: str) -> str:
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return ""
    return json.dumps({key: data[key] for key in PACKAGE_KEYS if key in data})


def _extract_sections(names: str, text: str) -> str:
    header = re.compile(rf"\s*\[+\s*{names}\s*[.:\]]")
    kept = []
    inside = False
    for line in text.splitlines():
        if re.match(r"\s*\[+[^\[\],]+\]+\s*(#.*)?$", line):
            inside = bool(header.match(line))
        if inside and line.strip():
            kept.append(line.strip())
    return "\n".join(kept)
