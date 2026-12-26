import re
from collections.abc import Iterable, Iterator

BLANK = re.compile(r"\{\{(?!c\d+::)(.+?)\}\}", flags=re.DOTALL)
COLLAPSIBLE_SPACES = re.compile(r"^ +| {2,}")
ENTITIES = ("&nbsp;", "&lt;", "&gt;", "&amp;")


def snippet(text: str) -> str:
    return (
        code_block(text) if "\n" in text.strip("\n") else f"<code>{escape(text)}</code>"
    )


def code_block(text: str) -> str:
    lines = [_keep_spaces(escape(line)) for line in text.strip("\n").split("\n")]
    return '<div class="code">' + "<br>".join(lines) + "</div>"


def escape(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    for entity in ENTITIES:
        text = text.replace(entity.replace("&", "&amp;"), entity)
    return text


def bullets(items: Iterable[str], ordered: bool = False) -> str:
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>"


def blank(text: str, numbers: Iterator[int]) -> str:
    return f"{{{{c{next(numbers)}::{text}}}}}"


def blanks(text: str, numbers: Iterator[int]) -> str:
    return BLANK.sub(lambda match: blank(match.group(1), numbers), text)


def _keep_spaces(line: str) -> str:
    return COLLAPSIBLE_SPACES.sub(_alternate_spaces, line)


def _alternate_spaces(run: re.Match[str]) -> str:
    return "".join("&nbsp;" if i % 2 == 0 else " " for i in range(len(run.group())))
