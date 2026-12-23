import re
from collections.abc import Iterable, Iterator

from ..build_apkg import code_block, escape

BLANK = re.compile(r"\{\{(?!c\d+::)(.+?)\}\}", flags=re.DOTALL)


def snippet(text: str) -> str:
    return (
        code_block(text) if "\n" in text.strip("\n") else f"<code>{escape(text)}</code>"
    )


def bullets(items: Iterable[str], ordered: bool = False) -> str:
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>"


def blank(text: str, numbers: Iterator[int]) -> str:
    return f"{{{{c{next(numbers)}::{text}}}}}"


def blanks(text: str, numbers: Iterator[int]) -> str:
    return BLANK.sub(lambda match: blank(match.group(1), numbers), text)
