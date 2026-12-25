import json
from dataclasses import dataclass, field
from pathlib import Path

from .format import Format


@dataclass(frozen=True)
class Deck:
    """Notes for one Anki deck, written as the JSON `lint-cards` and `build-apkg` read."""

    name: str
    notes: list[Format] = field(default_factory=list)

    def write(self, path: str | Path) -> None:
        notes = [{"index": i, **note.to_note()} for i, note in enumerate(self.notes)]
        _ = Path(path).write_text(
            json.dumps(
                {"deck": self.name, "notes": notes}, ensure_ascii=False, indent=1
            ),
            encoding="utf-8",
        )
