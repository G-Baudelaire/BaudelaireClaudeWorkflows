from dataclasses import dataclass
from typing import final

from .deck import Deck
from .deck_stats import DeckStats


@final
@dataclass(frozen=True)
class DeckValidator:
    deck: Deck
    stats: DeckStats

    def find_problems(self) -> list[str]:
        widths, empty = self.stats["column_counts"], self.stats["empty_backs"]
        duplicates = len(self.stats["duplicate_fronts"])
        no_header = "no header directives — Anki will guess the separator"
        checks = [
            (len(widths) > 1, f"inconsistent column counts: {widths}"),
            (empty, f"{empty} note(s) with an empty second field"),
            (duplicates, f"{duplicates} duplicate first field(s)"),
            (not self.deck.header_lines, no_header),
        ]
        return [problem for found, problem in checks if found]
