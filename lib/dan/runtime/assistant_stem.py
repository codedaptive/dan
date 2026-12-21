from pathlib import Path

from dan.ports.files import Files

from .is_director import is_director


def assistant_stem(files: Files, roles_dir: Path, name: str, row: dict) -> str:
    if is_director(row) and files.exists(roles_dir / "assistants" / "director.md"):
        return "director"
    if "role" in row:
        return row["role"].lower()
    if "agent" in row and files.exists(roles_dir / "assistants" / f"{row['agent']}.md"):
        return row["agent"]
    return name.lower()
