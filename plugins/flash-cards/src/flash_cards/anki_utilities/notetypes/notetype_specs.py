import json
from functools import cache
from importlib.resources import files
from typing import NotRequired, TypedDict, cast

from .note_type import NoteType

NOTETYPES = files(__package__) / "notetypes.json"
CONVERTED_MARK = " - from "
STOCK_REVERSED = "Basic (and reversed card)"


class TemplateSpec(TypedDict):
    name: str
    id: NotRequired[int]
    qfmt: str
    afmt: str


class NotetypeSpec(TypedDict):
    name: str
    id: int
    kind: str
    fields: list[str]
    field_ids: NotRequired[list[int]]
    sortf: NotRequired[int]
    templates: list[TemplateSpec]
    css: str


class NotetypesFile(TypedDict):
    notetypes: dict[str, NotetypeSpec]


@cache
def load_notetypes() -> dict[str, NotetypeSpec]:
    content = cast(NotetypesFile, json.loads(NOTETYPES.read_text(encoding="utf-8")))
    return content["notetypes"]


def get_anki_name(notetype: str) -> str:
    spec = load_notetypes().get(notetype)
    return spec["name"] if spec else notetype


def name_converted(target: str, source: str) -> str:
    return f"{target}{CONVERTED_MARK}{source}"


def strip_converted(notetype: str) -> str:
    return notetype.partition(CONVERTED_MARK)[0]


def identify_notetype(notetype: str | None) -> NoteType | None:
    name = strip_converted(notetype or "")
    specs = load_notetypes().items()
    return next((NoteType(k) for k, s in specs if name in (k, s["name"])), None)


def asks_both_sides(notetype: str | None) -> bool:
    if known := identify_notetype(notetype):
        return len(load_notetypes()[known]["templates"]) > 1
    return strip_converted(notetype or "") == STOCK_REVERSED
