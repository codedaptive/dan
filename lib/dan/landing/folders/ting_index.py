"""Register each worktree as a Ting overlay without seeding it first.

A failed registration is reported and leaves the folder unindexed.
Run `ccting init -y` only when the clone has no base index.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def index_folder(ports: LandingPorts, folder: Path) -> None:
    """Register directly against the base index. Use `init -y` only without a base.

    Report registration failures on stderr and leave the folder unindexed.
    """
    ccting = _ccting(ports)
    if not ccting:
        return
    base, _ = _indexed_clone(ports, folder)
    _ting(ports, [ccting, *_index_args(folder, base)], folder)


def index_folder_later(ports: LandingPorts, folder: Path) -> None:
    """Run the same indexing command detached, without a fallback on failure.

    Append output and exit status to ccting-index.log in the folder's own
    Git directory, outside the worktree.
    """
    ccting = _ccting(ports)
    if not ccting:
        return
    base, log = _indexed_clone(ports, folder)
    argv = ["/bin/sh", "-c", '"$0" "$@"; echo "ccting exited $?"', ccting, *_index_args(folder, base)]
    try:
        ports.proc.spawn_detached(argv, cwd=str(folder), log=str(log) if log else None)
    except ProcessError as error:
        print(f"ccting {folder}: {error}", file=sys.stderr)


def forget_folder(ports: LandingPorts, folder: Path) -> None:
    """`ccting project remove <folder>` then `ccting uninit --force <folder>` before the folder goes: the first drops
    the registration, the second the folder's own layer."""
    ccting = _ccting(ports)
    if ccting and getattr(ports, "files", None) and ports.files.is_dir(folder):
        _ting(ports, [ccting, "project", "remove", str(folder)], folder)
        _ting(ports, [ccting, "uninit", "--force", str(folder)], folder)


def _index_args(folder: Path, base: Path | None) -> list[str]:
    if base is None:
        return ["init", "-y", str(folder)]
    return ["project", "register", str(folder), "--base", str(base), "--kind", "overlay"]


def _indexed_clone(ports: LandingPorts, folder: Path) -> tuple[Path | None, Path | None]:
    """Return the indexed clone and the worktree's private log path when available."""
    try:
        result = ports.proc.run(["git", "-C", str(folder), "rev-parse", "--path-format=absolute",
                                 "--git-common-dir", "--git-dir"], stdin=None)
    except ProcessError:
        return None, None
    if result.returncode or not result.stdout:
        return None, None
    dirs = result.stdout.decode().splitlines()
    common = Path(dirs[0])
    log = Path(dirs[1]) / "ccting-index.log" if len(dirs) > 1 and dirs[1] else None
    files = getattr(ports, "files", None)
    if common.name == ".git" and files and files.exists(common.parent / ".ccting" / "ccting.db"):
        return common.parent, log
    return None, log


def _ccting(ports: LandingPorts) -> str | None:
    find_tool = getattr(ports, "find_tool", None)
    return find_tool("ccting")[0] if find_tool else None


def _ting(ports: LandingPorts, argv: list[str], folder: Path) -> None:
    try:
        result = ports.proc.run(argv, cwd=str(folder), stdin=None)
    except ProcessError as error:
        print(f"ccting {' '.join(argv[1:3])} {folder}: {error}", file=sys.stderr)
        return
    if result.returncode:
        print(f"ccting {' '.join(argv[1:3])} {folder} exited {result.returncode}: {result.text().strip()}"
              f" {result.stderr.decode(errors='replace').strip()}", file=sys.stderr)
