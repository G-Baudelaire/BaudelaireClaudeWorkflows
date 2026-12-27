import json
from html.parser import HTMLParser
from pathlib import Path
from typing import NotRequired, TypedDict, cast, override

from plugins.workflow.tests.temporary_repo import TemporaryRepo


class Arrow(TypedDict):
    to: str
    label: NotRequired[str]


class Step(TypedDict):
    id: str
    column: str
    row: int
    kind: str
    title: str
    runs: str
    fails: NotRequired[str]
    commands: NotRequired[list[str]]
    only_without: NotRequired[str]
    see: NotRequired[str]
    next: list[Arrow]


class Route(TypedDict):
    id: str
    name: str
    summary: str
    steps: list[Step]


class Chart(TypedDict):
    kinds: dict[str, str]
    commands: dict[str, list[str]]
    routes: list[Route]


class Page(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.tag: str = ""
        self.data: str = ""
        self.tags: list[str] = []
        self.loaded: list[str] = []
        self.feed(text)
        self.chart: Chart = cast(Chart, json.loads(self.data))

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        self.tag = values.get("id") or tag
        self.tags.append(tag)
        self.loaded += [value for name, value in attrs if value and name == "src"]
        if tag == "link":
            self.loaded.append(values.get("href") or "")

    @override
    def handle_endtag(self, tag: str) -> None:
        self.tag = ""

    @override
    def handle_data(self, data: str) -> None:
        if self.tag == "flowchart-data":
            self.data += data


def read_page(repo: TemporaryRepo) -> Page:
    return Page(Path(repo.write_page().stdout.strip()).read_text())
