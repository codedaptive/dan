"""Ting's index of a folder Dan makes or removes. Every folder land makes is a git worktree of the team's repo clone,
and Ting holds one base index of that clone: each folder is registered as an overlay over it when it is made, and
unregistered when it is removed."""
from __future__ import annotations

import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts

_SEED_THEN_REGISTER = ('"$0" project seed "$1" && exec "$0" project register "$1" --base "$2" --kind overlay'
                       ' || exec "$0" init -y "$1"')


def index_folder(ports: LandingPorts, folder: Path) -> None:
    """`ccting project seed <folder>`, then `ccting project register <folder> --base <repo clone> --kind overlay`,
    best effort: register turns the seeded index into the overlay. With no base index on the clone
    (.ccting/ccting.db), or a seed that fails, `ccting init -y <folder>` as before."""
    ccting = _ccting(ports)
    if not ccting:
        return
    base = _indexed_clone(ports, folder)
    if base and _ting(ports, [ccting, "project", "seed", str(folder)], folder) == 0:
        _ting(ports, [ccting, "project", "register", str(folder), "--base", str(base), "--kind", "overlay"], folder)
    else:
        _ting(ports, [ccting, "init", "-y", str(folder)], folder)


def index_folder_later(ports: LandingPorts, folder: Path) -> None:
    """index_folder started detached, so a cut never waits on Ting (Dan2x-Creator #15)."""
    ccting = _ccting(ports)
    if not ccting:
        return
    base = _indexed_clone(ports, folder)
    argv = (["/bin/sh", "-c", _SEED_THEN_REGISTER, ccting, str(folder), str(base)] if base
            else [ccting, "init", "-y", str(folder)])
    try:
        ports.proc.spawn_detached(argv, cwd=str(folder))
    except ProcessError as error:
        print(f"ccting {folder}: {error}", file=sys.stderr)


def forget_folder(ports: LandingPorts, folder: Path) -> None:
    """`ccting project remove <folder>` then `ccting uninit --force <folder>` before the folder goes: the first drops
    the registration, the second the folder's own layer."""
    ccting = _ccting(ports)
    if ccting and getattr(ports, "files", None) and ports.files.is_dir(folder):
        _ting(ports, [ccting, "project", "remove", str(folder)], folder)
        _ting(ports, [ccting, "uninit", "--force", str(folder)], folder)


def _indexed_clone(ports: LandingPorts, folder: Path) -> Path | None:
    """The repo clone the folder is a worktree of (its git common dir's parent) when the clone holds Ting's base
    index; else None."""
    try:
        result = ports.proc.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                stdin=None)
    except ProcessError:
        return None
    common = Path(result.stdout.decode().strip()) if not result.returncode and result.stdout.strip() else None
    if common is None or common.name != ".git":
        return None
    files = getattr(ports, "files", None)
    return common.parent if files and files.exists(common.parent / ".ccting" / "ccting.db") else None


def _ccting(ports: LandingPorts) -> str | None:
    find_tool = getattr(ports, "find_tool", None)
    return find_tool("ccting")[0] if find_tool else None


def _ting(ports: LandingPorts, argv: list[str], folder: Path) -> int | None:
    try:
        result = ports.proc.run(argv, cwd=str(folder), stdin=None)
    except ProcessError as error:
        print(f"ccting {' '.join(argv[1:3])} {folder}: {error}", file=sys.stderr)
        return None
    if result.returncode:
        print(f"ccting {' '.join(argv[1:3])} {folder} exited {result.returncode}: {result.text().strip()}"
              f" {result.stderr.decode(errors='replace').strip()}", file=sys.stderr)
    return result.returncode
