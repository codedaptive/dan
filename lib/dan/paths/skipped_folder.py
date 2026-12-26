from collections.abc import Set as AbstractSet


def skipped_folder(name: str, skip_dirs: AbstractSet[str] = frozenset()) -> bool:
    return name.startswith(".") or name in skip_dirs
