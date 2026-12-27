from pathlib import Path

from dan.zone.storage import is_file


def is_sibling_rust_root(target: Path, *, ports) -> bool:
    return is_file(target.parent / f"{target.name}.rs", ports=ports)
