from __future__ import annotations

import re
from collections import Counter

from config import Language

PYTHON = r"""\#\s*(
    flake8:\s*noqa | fmt:\s*(off|skip) | mypy: | noqa | nosec | pragma:\s*no\s*cover
    | pylint:\s*(disable|skip-file) | pyright: | ruff:\s*(disable|ignore|noqa)
    | type:\s*ignore
).*"""
RUST = r"""\#!?\[\s*(
    allow\s*\( | expect\s*\( | cfg_attr\s*\(.*\b(allow|expect)\s*\( | rustfmt::skip
).*"""
TYPESCRIPT = r"""(
    @ts-(expect-error|ignore|nocheck) | biome-ignore | (c8|istanbul|v8)\s+ignore
    | (eslint|oxlint)-disable | prettier-ignore
).*"""
PATTERNS = {
    Language.PYTHON: re.compile(PYTHON, re.VERBOSE),
    Language.RUST: re.compile(RUST, re.VERBOSE),
    Language.TYPESCRIPT: re.compile(TYPESCRIPT, re.VERBOSE),
}


def find_added_suppressions(language: Language, before: str, after: str) -> list[str]:
    if language not in PATTERNS:
        return []
    pattern = PATTERNS[language]
    added = _count_matches(pattern, after) - _count_matches(pattern, before)
    return list(added.elements())


def _count_matches(pattern: re.Pattern, text: str) -> Counter:
    return Counter(match[0].strip() for match in pattern.finditer(text))
