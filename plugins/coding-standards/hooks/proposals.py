from __future__ import annotations

from pathlib import Path

from comparison import find_root
from config import Config
from linter_settings import changes_linter_settings
from projects import find_project
from suppressions import find_added_suppressions


def handle_proposed_edit(event: dict, config: Config) -> dict:
    if event["tool_name"] not in ("Edit", "Write"):
        return {}
    root = find_root(event["cwd"])
    file = Path(event["tool_input"]["file_path"]).resolve()
    if root not in file.parents:
        return {}
    question = _find_question(config, str(file.relative_to(root)), event["tool_input"])
    return _ask_user(question) if question else {}


def _find_question(config: Config, path: str, tool_input: dict) -> str | None:
    before = _read_file(Path(tool_input["file_path"]))
    after = _apply_edit(before, tool_input)
    if changes_linter_settings(path, before, after):
        return f"Allow this change to linter settings in {path}?"
    project = find_project(config, path)
    if project is None:
        return None
    added = find_added_suppressions(project.language, before, after)
    return "\n".join([f"Allow this suppression in {path}?", *added]) if added else None


def _ask_user(question: str) -> dict:
    decision = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": question,
    }
    return {"hookSpecificOutput": decision}


def _read_file(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


def _apply_edit(before: str, tool_input: dict) -> str:
    if "content" in tool_input:
        return tool_input["content"]
    limit = -1 if tool_input.get("replace_all") else 1
    return before.replace(tool_input["old_string"], tool_input["new_string"], limit)
