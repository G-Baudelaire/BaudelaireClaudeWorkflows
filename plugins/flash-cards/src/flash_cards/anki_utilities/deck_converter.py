import csv
import io
import json
from dataclasses import asdict, dataclass
from functools import cached_property
from typing import final

from .deck import Deck, get_delimiter
from .protocols import Note


@final
@dataclass(frozen=True)
class DeckConverter:
    deck: Deck

    def to_json(self) -> str:
        return json.dumps(asdict(self.deck), indent=2, ensure_ascii=False)

    def to_text(self) -> str:
        text = io.StringIO()
        _ = text.write("\n".join(self._build_header_lines()) + "\n")
        delimiter = get_delimiter(self.deck.header)
        writer = csv.writer(text, delimiter=delimiter, lineterminator="\n")
        writer.writerows(self._build_row(note) for note in self.deck.notes)
        return text.getvalue()

    def _build_header_lines(self) -> list[str]:
        lines = self.deck.header_lines or ["#separator:tab", "#html:true"]
        declared = any(line.lower().startswith("#tags column") for line in lines)
        if declared or not self._tags_column:
            return lines
        return [*lines, f"#tags column:{self._tags_column}"]

    def _build_row(self, note: Note) -> list[str]:
        if not self._tags_column:
            return [*note.fields]
        position = self._tags_column - 1
        padding = [""] * (position - len(note.fields))
        fields = [*note.fields, *padding]
        return [*fields[:position], " ".join(note.tags), *fields[position:]]

    @cached_property
    def _tags_column(self) -> int | None:
        notes = self.deck.notes
        if self.deck.tags_column or not any(note.tags for note in notes):
            return self.deck.tags_column
        return max(len(note.fields) for note in notes) + 1
