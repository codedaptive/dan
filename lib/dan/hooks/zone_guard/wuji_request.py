"""wuji_request: whether a folder is one of this lane's Wuji request folders.

A request folder is a Wuji folder (wuji_folder) whose `wuji-folder.json` record has kind "request" and this lane's
zone. Files only, no git call, so the pretool hook stays quick.
Stdlib only.
"""
from pathlib import Path

from dan.hooks.zone_guard.wuji_folder import wuji_folder


def wuji_request(ctx, root: Path) -> bool:
    """True when root's .git is a file naming a git dir whose wuji-folder.json is a request record of this lane;
    False on anything else, a missing record and one that cannot be read (a WujiFault) included."""
    return wuji_folder(ctx, root) == "request"
