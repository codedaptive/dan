"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
from collections.abc import Callable

from dan.paths.local_binary import local_binary

GIT = "git"


def _assume_installed(path: str) -> bool:
    return True


def ccwuji_binary(expand: Callable[[str], str], exists: Callable[[str], bool] = _assume_installed) -> str:
    return local_binary(expand, exists, "ccwuji")
