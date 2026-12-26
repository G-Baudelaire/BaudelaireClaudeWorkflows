from dataclasses import dataclass

from .note import Note

DELIMITERS = {
    "tab": "\t",
    "comma": ",",
    "semicolon": ";",
    "colon": ":",
    "space": " ",
    "pipe": "|",
}
COLUMN_NAMES = ("tags", "guid", "notetype", "deck")


@dataclass(frozen=True)
class Deck:
    header: dict[str, str]
    header_lines: list[str]
    tags_column: int | None
    notes: list[Note]

    @property
    def columns(self) -> dict[str, int]:
        tags = {"tags": self.tags_column} if self.tags_column else {}
        return {**parse_columns(self.header), **tags}


def parse_columns(header: dict[str, str]) -> dict[str, int]:
    values = {name: header.get(f"{name} column", "") for name in COLUMN_NAMES}
    positions = {name: int(text) for name, text in values.items() if text.isdigit()}
    return {name: position for name, position in positions.items() if position}


def get_delimiter(header: dict[str, str]) -> str:
    name = header.get("separator", "tab").lower()
    return DELIMITERS.get(name, name if len(name) == 1 else "\t")
