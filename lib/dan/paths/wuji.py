"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
import os
from collections.abc import Callable

from dan.paths.folder_record import folder_record

GIT = "/opt/homebrew/bin/git"


def ccwuji_binary(expand: Callable[[str], str]) -> str:
    """A relative HOME must never select an executable under the working directory."""
    installed = expand("~/.local/bin/ccwuji")
    return installed if os.path.isabs(installed) else "ccwuji"


def folder_record_paths(text: str) -> list[str]:
    record = folder_record(text)
    return [*record.work_order_paths, *record.needed_paths]
