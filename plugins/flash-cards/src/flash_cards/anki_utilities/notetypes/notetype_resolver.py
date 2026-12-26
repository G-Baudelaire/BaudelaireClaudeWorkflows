from dataclasses import dataclass
from typing import final

from anki.collection import Collection
from anki.models import NotetypeDict

from .notetype_installer import NotetypeInstaller
from .notetype_specs import get_anki_name, identify_notetype, load_notetypes


@final
@dataclass(frozen=True)
class NotetypeResolver:
    collection: Collection

    def resolve(self, name: str) -> NotetypeDict:
        if existing := self.collection.models.by_name(get_anki_name(name)):
            return existing
        known = identify_notetype(name)
        if known is None:
            known_names = ", ".join(load_notetypes())
            raise ValueError(f"unknown note type {name!r}: use one of {known_names}")
        return NotetypeInstaller(self.collection).install(load_notetypes()[known])
