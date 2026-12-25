"""Register each worktree as a Ting overlay without seeding it first.

A failed registration is reported and leaves the folder unindexed.
Run `ccting init -y` only when the clone has no base index.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.files import is_file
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
    """Unregister a folder that holds its own index; report any other registration covering it and leave it."""
    ccting = _ccting(ports)
    if not (ccting and getattr(ports, "files", None) and ports.files.is_dir(folder)):
        return
    real = Path(ports.files.realpath(folder))
    covering = _covering_roots(ports, ccting, folder, real)
    if _has_own_index(ports, folder, real) and any(resolved == real for _, resolved in covering):
        _ting(ports, [ccting, "project", "remove", str(folder)], folder)
        return
    for root, _ in covering:
        print(f"ccting {folder}: left {root} registered", file=sys.stderr)


def forget_gone_folder(ports: LandingPorts, clone: Path, folder: Path) -> None:
    """Unregister a folder that no longer exists, running ccting in the clone.

    When an ancestor or nested folder is registered, or another registration uses the folder's own .git,
    report the registrations at, above and below the folder and leave them all.
    """
    ccting = _ccting(ports)
    if not ccting:
        return
    real = Path(ports.files.realpath(folder))
    rows = [(root, Path(ports.files.realpath(root)), Path(ports.files.realpath(common)) if common else None)
            for root, common in _registered_projects(ports, ccting, clone)]
    related = [(root, resolved) for root, resolved, _ in rows
               if real.is_relative_to(resolved) or resolved.is_relative_to(real)]
    own_git_users = {resolved for _, resolved, common in rows if common == real / ".git"}
    shared = any(resolved != real for _, resolved in related) or (real in own_git_users and len(own_git_users) > 1)
    for root, _ in related:
        if shared:
            print(f"ccting {folder}: left {root} registered", file=sys.stderr)
        else:
            _ting(ports, [ccting, "project", "remove", root], clone)


def _covering_roots(ports: LandingPorts, ccting: str, cwd: Path, real: Path) -> list[tuple[str, Path]]:
    return [(root, resolved) for root, _ in _registered_projects(ports, ccting, cwd)
            if real.is_relative_to(resolved := Path(ports.files.realpath(root)))]


def _registered_projects(ports: LandingPorts, ccting: str, folder: Path) -> list[tuple[str, str | None]]:
    try:
        result = ports.proc.run([ccting, "project", "list", "--json"], cwd=str(folder), stdin=None)
        if not result.returncode:
            return [(project["root"], project.get("commonDir")) for project in json.loads(result.stdout)["projects"]]
        problem = f"exited {result.returncode}"
    except (ProcessError, ValueError, KeyError, TypeError) as error:
        problem = repr(error)
    print(f"ccting project list {folder}: {problem}", file=sys.stderr)
    return []


def _has_own_index(ports: LandingPorts, folder: Path, real: Path) -> bool:
    index = folder / ".ccting" / "ccting.db"
    return is_file(ports.files, index) and Path(ports.files.realpath(index)) == real / ".ccting" / "ccting.db"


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
