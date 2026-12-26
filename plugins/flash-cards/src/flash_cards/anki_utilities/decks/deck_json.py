import json
from pathlib import Path
from typing import NotRequired, TypedDict, cast


class NoteJson(TypedDict):
    index: NotRequired[int]
    fields: list[str]
    tags: list[str]
    cloze: NotRequired[bool]
    guid: NotRequired[str]
    notetype: NotRequired[str]
    deck: NotRequired[str]


class DeckJson(TypedDict):
    deck: NotRequired[str]
    header: NotRequired[dict[str, str]]
    header_lines: NotRequired[list[str]]
    tags_column: NotRequired[int | None]
    notes: list[NoteJson]


def load_deck_json(path: str | Path) -> DeckJson:
    return cast(DeckJson, json.loads(Path(path).read_text(encoding="utf-8")))
