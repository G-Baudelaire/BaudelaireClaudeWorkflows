from pathlib import Path

from anki.collection import Collection, ImportAnkiPackageRequest
from anki.models import NotetypeId


def import_package(collection: Collection, path: str) -> None:
    if not Path(path).is_file():
        raise FileNotFoundError(f"no package at {path}")
    rename_stock_notetypes(collection)
    _ = collection.import_anki_package(ImportAnkiPackageRequest(package_path=path))


def rename_stock_notetypes(collection: Collection) -> None:
    for entry in collection.models.all_names_and_ids():
        notetype = collection.models.get(NotetypeId(entry.id))
        if notetype:
            notetype["name"] = f"scratch {entry.id} {entry.name}"
            _ = collection.models.update_dict(notetype)
