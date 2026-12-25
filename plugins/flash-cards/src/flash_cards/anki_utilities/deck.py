from dataclasses import dataclass

from .protocols import Note

DELIMITERS = {
    "tab": "\t",
    "comma": ",",
    "semicolon": ";",
    "colon": ":",
    "space": " ",
    "pipe": "|",
}


@dataclass(frozen=True)
class Deck:
    header: dict[str, str]
    header_lines: list[str]
    tags_column: int | None
    notes: list[Note]


def get_delimiter(header: dict[str, str]) -> str:
    name = header.get("separator", "tab").lower()
    return DELIMITERS.get(name, name if len(name) == 1 else "\t")
