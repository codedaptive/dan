"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
from collections.abc import Callable

from dan.paths.folder_record import folder_record
from dan.paths.local_binary import local_binary

GIT = "/opt/homebrew/bin/git"


def ccwuji_binary(expand: Callable[[str], str]) -> str:
    return local_binary(expand, "ccwuji")


def folder_record_paths(text: str) -> list[str]:
    record = folder_record(text)
    return [*record.work_order_paths, *record.needed_paths]
