import csv
import io
import json
from dataclasses import asdict, dataclass
from functools import cached_property
from typing import final

from ..notetypes.notetype_specs import get_anki_name
from .deck import COLUMN_NAMES, Deck, get_delimiter
from .note import Note


@final
@dataclass(frozen=True)
class DeckConverter:
    deck: Deck

    def to_json(self) -> str:
        notes = [_drop_unset(asdict(note)) for note in self.deck.notes]
        content = {**asdict(self.deck), "notes": notes}
        return json.dumps(content, indent=2, ensure_ascii=False)

    def to_text(self) -> str:
        header = "\n".join(self._build_header_lines()) + "\n"
        return header + "".join(map(self._format_row, self.deck.notes))

    def _build_header_lines(self) -> list[str]:
        lines = self.deck.header_lines or ["#separator:tab", "#html:true"]
        declared = [line.lower().partition(":")[0] for line in lines]
        directives = {f"#{name} column": at for name, at in self._columns.items()}
        missing = [name for name in directives if name not in declared]
        return [*lines, *(f"{name}:{directives[name]}" for name in missing)]

    def _format_row(self, note: Note) -> str:
        row = self._build_row(note)
        looks_like_comment = row[:1] and row[0].startswith("#")
        quoting = csv.QUOTE_ALL if looks_like_comment else csv.QUOTE_MINIMAL
        delimiter = get_delimiter(self.deck.header)
        text = io.StringIO()
        writer = csv.writer(
            text, delimiter=delimiter, lineterminator="\n", quoting=quoting
        )
        writer.writerows([row])
        return text.getvalue()

    def _build_row(self, note: Note) -> list[str]:
        cells = {at: _get_cell(note, name) for name, at in self._columns.items()}
        width = max([len(note.fields) + len(cells), *cells])
        fields = iter(note.fields)
        positions = range(1, width + 1)
        return [cells[at] if at in cells else next(fields, "") for at in positions]

    @cached_property
    def _columns(self) -> dict[str, int]:
        notes, declared = self.deck.notes, self.deck.columns
        names = COLUMN_NAMES if any(note.guid for note in notes) else ("tags",)
        used = [name for name in names if any(_get_cell(note, name) for note in notes)]
        missing = [name for name in used if name not in declared]
        width = max((len(note.fields) for note in notes), default=0) + len(declared)
        start = max([width, *declared.values()]) + 1
        return {**declared, **{name: at for at, name in enumerate(missing, start)}}


def _drop_unset(note: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in note.items() if value is not None}


def _get_cell(note: Note, name: str) -> str:
    cells = {
        "tags": " ".join(note.tags),
        "guid": note.guid,
        "notetype": get_anki_name(note.notetype or ""),
        "deck": note.deck,
    }
    return cells[name] or ""
