"""Executables used for Wuji folders, including the reads Wuji delegates to Git."""
import json
import os
from collections.abc import Callable

GIT = "/opt/homebrew/bin/git"
_KINDS = ("request", "zone", "attempt")


def ccwuji_binary(expand: Callable[[str], str]) -> str:
    """A relative HOME must never select an executable under the working directory."""
    installed = expand("~/.local/bin/ccwuji")
    return installed if os.path.isabs(installed) else "ccwuji"


def folder_record_paths(text: str) -> list[str]:
    try:
        record = json.loads(text)
    except RecursionError as error:
        raise ValueError("JSON is nested too deeply") from error
    if not isinstance(record, dict):
        raise ValueError("not a JSON object")
    if record.get("kind") not in _KINDS:
        raise ValueError(f"its kind is not one of {', '.join(_KINDS)}")
    if not isinstance(record.get("zone"), str):
        raise ValueError("it names no zone")
    paths = []
    for key in ("work_order_paths", "needed_paths"):
        listed = record.get(key, [])
        if not isinstance(listed, list):
            raise ValueError(f"{key} is not a list")
        if not all(isinstance(path, str) for path in listed):
            raise ValueError(f"{key} holds a non-string")
        paths.extend(listed)
    return paths
