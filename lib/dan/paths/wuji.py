"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
from collections.abc import Callable

from dan.paths.folder_record import folder_record
from dan.paths.local_binary import local_binary

GIT = "/opt/homebrew/bin/git"


def _assume_installed(path: str) -> bool:
    return True


def ccwuji_binary(expand: Callable[[str], str], exists: Callable[[str], bool] = _assume_installed) -> str:
    return local_binary(expand, exists, "ccwuji")


def folder_record_paths(text: str) -> list[str]:
    record = folder_record(text)
    return [*record.work_order_paths, *record.needed_paths]
