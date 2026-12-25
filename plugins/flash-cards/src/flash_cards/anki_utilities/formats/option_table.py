import itertools
from collections.abc import Mapping
from dataclasses import dataclass
from typing import final, override

from ..build_apkg import escape
from ..note_type import NoteType
from .format import Format
from .markup import blank, blanks


@final
@dataclass(frozen=True, kw_only=True)
class OptionTable(Format):
    """The command's synopsis with its arguments blanked (or a bold heading), then a
    table with one row per flag. The flag and its meaning are blanked separately, so
    every flag is tested in both directions.

    Good for: command-line flags, operators, key bindings and meta-commands. Cover the
    flags that matter, not the whole man page.
    """

    notetype = NoteType.CLOZE

    options: Mapping[str, str]
    synopsis: str = ""
    heading: str = ""
    extra: str = ""

    @override
    def fields(self) -> list[str]:
        numbers = itertools.count(1)
        lead = (
            f"<code>{blanks(escape(self.synopsis), numbers)}</code>"
            if self.synopsis
            else f"<b>{self.heading}</b>"
        )
        rows = "".join(
            f"<tr><td><code>{blank(escape(flag), numbers)}</code></td>"
            + f"<td>{blank(meaning, numbers)}</td></tr>"
            for flag, meaning in self.options.items()
        )
        return [f'{lead}<br><br><table cellpadding="4">{rows}</table>', self.extra]
