from dataclasses import dataclass
from typing import final

from anki.collection import Collection
from anki.consts import MODEL_CLOZE, MODEL_STD
from anki.models import FieldDict, NotetypeDict, NotetypeId, TemplateDict

from .notetype_specs import NotetypeSpec, TemplateSpec

UNSAVED_ID = 0
ID_COLUMNS = (
    ("notetypes", "id"),
    ("fields", "ntid"),
    ("templates", "ntid"),
    ("notes", "mid"),
)


@final
@dataclass(frozen=True)
class NotetypeInstaller:
    collection: Collection

    def install(self, spec: NotetypeSpec) -> NotetypeDict:
        existing = self.collection.models.get(NotetypeId(spec["id"]))
        return existing or self.add(self._build_notetype(spec), spec["id"])

    def add(self, notetype: NotetypeDict, notetype_id: int) -> NotetypeDict:
        models = self.collection.models
        assigned_id = models.add_dict(notetype).id
        if assigned_id != notetype_id:
            self._force_id(assigned_id, notetype_id)
        created = models.get(NotetypeId(notetype_id))
        if created is None:
            raise RuntimeError(f"note type {notetype['name']!r} was not installed")
        return created

    def _build_notetype(self, spec: NotetypeSpec) -> NotetypeDict:
        notetype = self.collection.models.new(spec["name"])
        notetype["id"] = UNSAVED_ID
        notetype["type"] = MODEL_CLOZE if spec["kind"] == "cloze" else MODEL_STD
        notetype["css"] = spec["css"]
        notetype["sortf"] = spec.get("sortf", 0)
        notetype["flds"] = self._build_fields(spec)
        notetype["tmpls"] = [self._build_template(item) for item in spec["templates"]]
        return notetype

    def _build_fields(self, spec: NotetypeSpec) -> list[FieldDict]:
        fields = [self.collection.models.new_field(name) for name in spec["fields"]]
        if field_ids := spec.get("field_ids"):
            for field, field_id in zip(fields, field_ids, strict=True):
                field["id"] = field_id
        return fields

    def _build_template(self, spec: TemplateSpec) -> TemplateDict:
        template = self.collection.models.new_template(spec["name"])
        template["qfmt"] = spec["qfmt"]
        template["afmt"] = spec["afmt"]
        if template_id := spec.get("id"):
            template["id"] = template_id
        return template

    def _force_id(self, old_id: int, new_id: int) -> None:
        database = self.collection.db
        if database is None:
            raise RuntimeError("the collection is closed")
        for table, column in ID_COLUMNS:
            query = f"update {table} set {column} = ? where {column} = ?"
            _ = database.execute(query, new_id, old_id)
