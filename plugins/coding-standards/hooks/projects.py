from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from comparison import find_root
from config import Config, Language, Project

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


@dataclass(frozen=True)
class EditedFile:
    root: Path
    path: str
    project: Project


def find_edited_file(event: dict, config: Config) -> EditedFile | None:
    root = find_root(event["cwd"])
    file = Path(event["tool_input"]["file_path"]).resolve()
    if root not in file.parents:
        return None
    path = str(file.relative_to(root))
    project = find_project(config, path)
    return EditedFile(root, path, project) if project else None


def find_project(config: Config, path: str) -> Project | None:
    language = EXTENSIONS.get(Path(path).suffix)
    parents = [str(parent) for parent in Path(path).parents]
    matches = [
        project
        for project in config.projects
        if project.language == language and str(Path(project.path)) in parents
    ]
    return max(matches, key=lambda p: len(Path(p.path).parts), default=None)
