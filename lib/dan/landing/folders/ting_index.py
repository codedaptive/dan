"""Ting's index of a folder Dan makes or removes. Jin asks Ting for reach and test levels, and refuses a folder Ting has
not indexed, so every zone and request folder is indexed when it is made and its index dropped when it is removed."""
from __future__ import annotations

import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def index_folder(ports: LandingPorts, folder: Path) -> None:
    """`ccting init -y <folder>`, best effort: a folder without an index makes Jin refuse with the same fix."""
    _ting(ports, ["init", "-y", str(folder)], folder)


def index_folder_later(ports: LandingPorts, folder: Path) -> None:
    """`ccting init -y <folder>` started in the background, so a cut never waits on Ting's index queue (Dan2x-Creator
    #15, 12-17: 45 inits queued behind one builder held every cut for up to 41 minutes). Jin refuses the folder until
    the index is built, with the same fix, so the lead can start reading while it builds."""
    find_tool = getattr(ports, "find_tool", None)
    ccting = find_tool("ccting")[0] if find_tool else None
    if not ccting:
        return
    try:
        ports.proc.spawn_detached([ccting, "init", "-y", str(folder)], cwd=str(folder))
    except ProcessError as error:
        print(f"ccting init {folder}: {error}", file=sys.stderr)


def forget_folder(ports: LandingPorts, folder: Path) -> None:
    """`ccting uninit --force <folder>` before the folder goes, so Ting keeps no index of a folder that is gone."""
    if getattr(ports, "files", None) and ports.files.is_dir(folder):
        _ting(ports, ["uninit", "--force", str(folder)], folder)


def _ting(ports: LandingPorts, args: list[str], folder: Path) -> None:
    find_tool = getattr(ports, "find_tool", None)   # ports built for a step that runs no tool have none
    ccting = find_tool("ccting")[0] if find_tool else None
    if not ccting:
        return
    try:
        result = ports.proc.run([ccting, *args], cwd=str(folder), stdin=None)
    except ProcessError as error:
        print(f"ccting {args[0]} {folder}: {error}", file=sys.stderr)
        return
    if result.returncode:
        print(f"ccting {args[0]} {folder} exited {result.returncode}", file=sys.stderr)
