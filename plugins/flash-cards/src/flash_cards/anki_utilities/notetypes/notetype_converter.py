import hashlib
from dataclasses import dataclass
from typing import cast, final

from anki.collection import Collection
from anki.models import NotetypeDict, NotetypeId
from anki.notes import Note

from .notetype_installer import NotetypeInstaller
from .notetype_specs import name_converted

type Part = dict[str, int | str | None]


@final
@dataclass(frozen=True)
class NotetypeConverter:
    collection: Collection

    def convert(self, note: Note, target: NotetypeDict) -> Note:
        source = cast(NotetypeDict, note.note_type())
        self.move(note, self._get_bridge(source, target))
        return self.collection.get_note(note.id)

    def move(self, note: Note, target: NotetypeDict) -> None:
        models = self.collection.models
        info = models.change_notetype_info(
            old_notetype_id=note.mid, new_notetype_id=_get_id(target)
        )
        info.input.note_ids.append(note.id)
        _ = models.change_notetype_of_notes(info.input)

    def _get_bridge(self, source: NotetypeDict, target: NotetypeDict) -> NotetypeDict:
        name = name_converted(cast(str, target["name"]), cast(str, source["name"]))
        existing = self.collection.models.by_name(name)
        return existing or self._create_bridge(name, source, target)

    def _create_bridge(
        self, name: str, source: NotetypeDict, target: NotetypeDict
    ) -> NotetypeDict:
        bridge = self.collection.models.copy(target, add=False)
        bridge["name"] = name
        for parts in ("flds", "tmpls"):
            _reuse_ids(cast(list[Part], bridge[parts]), cast(list[Part], source[parts]))
        bridge_id = _derive_id(_get_id(target), _get_id(source))
        return NotetypeInstaller(self.collection).add(bridge, bridge_id)


def _get_id(notetype: NotetypeDict) -> NotetypeId:
    return cast(NotetypeId, notetype["id"])


def _reuse_ids(parts: list[Part], originals: list[Part]) -> None:
    if any(original.get("id") is None for original in originals):
        raise ValueError("the old note type has no field ids: change it inside Anki")
    used, wanted = {p["id"] for p in parts}, {o["id"] for o in originals}
    spare = {o["name"]: o["id"] for o in originals if o["id"] not in used}
    unmatched = [part for part in parts if part["id"] not in wanted]
    ranked = sorted(unmatched, key=lambda part: part["name"] not in spare)
    for part in ranked:
        if spare:
            name = part["name"] if part["name"] in spare else next(iter(spare))
            part["id"] = spare.pop(name)


def _derive_id(target_id: int, source_id: int) -> int:
    digest = hashlib.sha1(f"{target_id}:{source_id}".encode()).hexdigest()
    return int(digest[:12], 16)
