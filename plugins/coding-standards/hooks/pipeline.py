from __future__ import annotations

import json
import sys
from enum import Enum

from config import ConfigError, find_config, load_config
from edits import handle_edit
from proposals import handle_proposed_edit

HANDLERS = {
    "PreToolUse": handle_proposed_edit,
    "PostToolUse": handle_edit,
}


class ReportingEvent(str, Enum):
    SESSION_START = "SessionStart"
    STOP = "Stop"


def main() -> None:
    output = handle_event(json.load(sys.stdin))
    if output:
        print(json.dumps(output))


def handle_event(event: dict) -> dict:
    path = find_config(event["cwd"])
    if path is None:
        return {}
    try:
        config = load_config(path)
    except ConfigError as error:
        return report_skip(event, f"{path} is invalid: {error}")
    handler = HANDLERS.get(event["hook_event_name"])
    return handler(event, config) if handler else {}


def report_skip(event: dict, problem: str) -> dict:
    if event["hook_event_name"] not in list(ReportingEvent):
        return {}
    return {"systemMessage": f"coding-standards checks skipped: {problem}"}


if __name__ == "__main__":
    main()
