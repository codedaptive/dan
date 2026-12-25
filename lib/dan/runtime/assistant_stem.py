from pathlib import Path

from dan.model.is_director import is_director
from dan.ports.files import Files


def assistant_stem(files: Files, roles_dir: Path, name: str, row: dict) -> str:
    if is_director(row) and files.exists(roles_dir / "assistants" / "director.md"):
        return "director"
    return row.get("role", name).lower()
