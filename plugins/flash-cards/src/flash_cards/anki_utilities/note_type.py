from enum import StrEnum


class NoteType(StrEnum):
    """The note types in notetypes.json, by their key there."""

    BASIC = "basic"
    BASIC_REVERSED = "basic_reversed"
    CLOZE = "cloze"
