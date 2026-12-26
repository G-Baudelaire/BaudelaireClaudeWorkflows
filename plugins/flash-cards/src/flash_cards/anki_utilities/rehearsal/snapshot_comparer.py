from dataclasses import dataclass
from typing import final

from ..anki_collection.collection_snapshot import (
    CardState,
    CollectionSnapshot,
    NoteState,
)

PERSONAL_TAGS = frozenset({"leech", "marked"})


@final
@dataclass(frozen=True)
class SnapshotComparer:
    before: CollectionSnapshot
    after: CollectionSnapshot
    updated_notes: frozenset[int]

    def find_problems(self) -> list[str]:
        counts = {**self._count_note_problems(), **self._count_card_problems()}
        return [f"{count} {problem}" for problem, count in counts.items() if count]

    def _count_note_problems(self) -> dict[str, int]:
        pairs = self._pair_notes()
        added_types = self.after.notetypes - self.before.notetypes
        return {
            "note type(s) forked": sum(name.endswith("+") for name in added_types),
            "existing note(s) removed": len(self.before.notes) - len(pairs),
            "note(s) outside the package changed": self._count_unexpected_changes(),
            "note(s) lost tags": sum(_lost_tags(*pair) for pair in pairs),
            "note(s) lost content": sum(_lost_content(*pair) for pair in pairs),
        }

    def _count_card_problems(self) -> dict[str, int]:
        pairs = self._pair_cards()
        reviews = abs(self.after.review_count - self.before.review_count)
        return {
            "existing card(s) removed": len(self.before.cards) - len(pairs),
            "card(s) added to existing notes": self._count_extra_cards(),
            "card(s) with changed scheduling": sum(_rescheduled(*p) for p in pairs),
            "card(s) on a different template": sum(_moved(*p) for p in pairs),
            "review log entries added or removed": reviews,
        }

    def _pair_notes(self) -> list[tuple[NoteState, NoteState]]:
        after = self.after.notes
        notes = self.before.notes.items()
        return [(note, after[key]) for key, note in notes if key in after]

    def _pair_cards(self) -> list[tuple[CardState, CardState]]:
        after = self.after.cards
        cards = self.before.cards.items()
        return [(card, after[key]) for key, card in cards if key in after]

    def _count_unexpected_changes(self) -> int:
        after = self.after.notes
        others = self.before.notes.keys() & after.keys() - self.updated_notes
        return sum(self.before.notes[key] != after[key] for key in others)

    def _count_extra_cards(self) -> int:
        added = self.after.cards.keys() - self.before.cards.keys()
        return sum(self.after.cards[key].note_id in self.before.notes for key in added)


def _lost_tags(before: NoteState, after: NoteState) -> bool:
    return bool(before.tags - after.tags - PERSONAL_TAGS)


def _lost_content(before: NoteState, after: NoteState) -> bool:
    if before.notetype_id == after.notetype_id:
        return False
    fields = before.fields.items()
    return any(value and after.fields.get(key) != value for key, value in fields)


def _rescheduled(before: CardState, after: CardState) -> bool:
    return before.schedule != after.schedule


def _moved(before: CardState, after: CardState) -> bool:
    return before.template != after.template
