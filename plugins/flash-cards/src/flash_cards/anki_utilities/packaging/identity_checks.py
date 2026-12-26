from collections import Counter
from dataclasses import replace

from ..decks.deck_json import NoteJson
from ..decks.note import Note
from ..decks.note_index import Match, NoteIndex


def check_repeated_guids(notes: list[NoteJson]) -> None:
    counts = Counter(guid for note in notes if (guid := note.get("guid")))
    if repeated := [guid for guid, count in counts.items() if count > 1]:
        raise ValueError(f"guid used by more than one note: {', '.join(repeated)}")


def check_unknown_guids(notes: list[Note], base: list[Note]) -> None:
    known = {note.guid for note in base}
    if unknown := [note for note in notes if note.guid and note.guid not in known]:
        found = ", ".join(f"{note.guid} ({note.front})" for note in unknown)
        raise ValueError(f"guid not in the base deck, is it the right export? {found}")


def check_lost_guids(matches: list[tuple[Note, list[Match]]]) -> None:
    lost = [
        f"note {note.index} ({note.front}) matches guid {match.note.guid}"
        for note, found in matches
        for match in found
        if match.is_duplicate
    ]
    if lost:
        raise ValueError(f"existing note without its guid: {'; '.join(lost)}")


def match_new_notes(
    notes: list[Note], base: list[Note]
) -> list[tuple[Note, list[Match]]]:
    types = {note.guid: note.notetype for note in base}
    kept = [note for note in notes if note.guid]
    edited = [replace(n, notetype=n.notetype or types.get(n.guid)) for n in kept]
    guids = {note.guid for note in kept}
    index = NoteIndex([*edited, *(note for note in base if note.guid not in guids)])
    return [(note, index.find_matches(note)) for note in notes if not note.guid]
