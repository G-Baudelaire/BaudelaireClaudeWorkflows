from collections import Counter
from dataclasses import dataclass
from typing import TypedDict, final

from .deck import Deck


class DeckStats(TypedDict):
    notes: int
    header: dict[str, str]
    column_counts: dict[int, int]
    tagged_notes: int
    untagged_notes: int
    distinct_tags: dict[str, int]
    duplicate_fronts: list[str]
    empty_backs: int


@final
@dataclass(frozen=True)
class DeckStatsAggregator:
    deck: Deck

    def aggregate(self) -> DeckStats:
        return {
            "notes": len(self.deck.notes),
            "header": self.deck.header,
            "column_counts": self._count_columns(),
            "tagged_notes": sum(bool(note.tags) for note in self.deck.notes),
            "untagged_notes": sum(not note.tags for note in self.deck.notes),
            "distinct_tags": self._count_tags(),
            "duplicate_fronts": self._find_duplicate_fronts(),
            "empty_backs": self._count_empty_backs(),
        }

    def _count_columns(self) -> dict[int, int]:
        tags_width = 1 if self.deck.tags_column else 0
        return dict(Counter(len(note.fields) + tags_width for note in self.deck.notes))

    def _count_tags(self) -> dict[str, int]:
        return dict(Counter(tag for note in self.deck.notes for tag in note.tags))

    def _find_duplicate_fronts(self) -> list[str]:
        notes = self.deck.notes
        fronts = Counter(note.fields[0].strip() for note in notes if note.fields)
        return [front for front, count in fronts.items() if count > 1]

    def _count_empty_backs(self) -> int:
        notes = [note for note in self.deck.notes if not note.is_cloze]
        backs = ["".join(note.fields[1:2]) for note in notes]
        return sum(not back.strip() for back in backs)
