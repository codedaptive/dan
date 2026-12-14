import re
from pathlib import Path
from urllib.parse import unquote

from dan.model.history import ZIT_LOCK_PREFIX


def read_lsof(text: str) -> dict[int, dict[str, str | None]]:
    """Read each process's cwd and open zit lock zone and path from lsof -Fpfn fields."""
    out = {}
    entry = None
    cwd = False
    for line in text.splitlines():
        field, value = line[:1], line[1:]
        if field == "p":
            cwd = False
            entry = None
            if value.isdecimal():
                entry = out[int(value)] = {"cwd": None, "zit": None, "zit_lock": None}
        elif field == "f":
            cwd = value == "cwd"
        elif field == "n" and entry is not None:
            if cwd:
                entry["cwd"] = value
            elif lock := re.fullmatch(re.escape(ZIT_LOCK_PREFIX) + r"(.+)\.lock", Path(value).name):
                entry["zit"] = unquote(lock[1])
                entry["zit_lock"] = value
    return out
