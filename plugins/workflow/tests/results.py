import json
import re
from subprocess import CompletedProcess
from typing import cast


def assert_silent(result: CompletedProcess[str]) -> None:
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def read_notice(result: CompletedProcess[str]) -> str:
    return cast(dict[str, str], json.loads(result.stdout))["systemMessage"]


def read_hook_output(result: CompletedProcess[str]) -> dict[str, str]:
    output = cast(dict[str, dict[str, str]], json.loads(result.stdout))
    return output["hookSpecificOutput"]


def list_pairs(result: CompletedProcess[str]) -> list[str]:
    assert "Similar functions: " in result.stdout
    assert "could not run" not in result.stdout
    lines = re.finditer(r"^[01]\.\d\d (.+ ~ .+)$", result.stdout, re.MULTILINE)
    return [line[1] for line in lines]
