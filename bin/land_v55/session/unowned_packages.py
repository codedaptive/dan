"""The code package folders no lane covers (R-41 item 1, docs/RULINGS.md; SPEC v5.5 §2's ZWT row): the orc zone holds
only root files, docs, manifests and scripts, so a package folder under no lane's path would fall to it. check-team
and init refuse such a manifest with these lines.

Standalone: package_checks.py (codeteam-check-team's rows) loads this file by path, so it reads nothing of
bin/codeteam's namespace.
"""
from __future__ import annotations

host: object  # set by bind in this folder's __init__.py; this file reads none of it

import fnmatch
import importlib.util
import os
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

_HOOK = Path(__file__).resolve().parents[3] / "share" / "claude-hooks" / "code_package_folder.py"
_GLOB_CHARS = frozenset("*?[")


def unowned_packages(repo: Path, ref: str, lanes: Sequence[Mapping]) -> list[str]:
    """One line, `<folder> has no lane; its code would fall to the orc zone`, per code package folder tracked at ref
    (a folder below the root holding a marker of share/claude-hooks/code_package_folder.py) that no lane covers;
    folders relative to repo, posix, sorted; a byte of a folder name that is not UTF-8 shows as \\xNN. A lane with
    `repo` set lives in another repository and covers nothing here. An unknown ref raises CalledProcessError."""
    hook = _load_hook()
    # -z: without it git quotes a non-ASCII path ("caf\303\251/Cargo.toml"), which no marker name matches. Bytes,
    # decoded by os.fsdecode: a path that is not UTF-8 keeps its real bytes (as surrogates) for Path and matching.
    out = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", "--name-only", ref],
                         capture_output=True, check=True).stdout
    tracked = [os.fsdecode(rel) for rel in out.split(b"\0")[:-1]]
    root = Path(repo).resolve()
    folders = set()
    for rel in tracked:
        if PurePosixPath(rel).name in hook.PACKAGE_MARKERS:
            folder = hook.code_package_folder(Path(repo) / rel, repo)
            if folder is not None:
                folders.add(folder.relative_to(root).as_posix())
    patterns = [p for lane in lanes if not lane.get("repo") for p in _lane_patterns(lane)]
    # Printed from the folder's bytes with backslashreplace, so no surrogate reaches a stream; matching used the real bytes.
    return [os.fsencode(folder).decode("utf-8", "backslashreplace")
            + " has no lane; its code would fall to the orc zone"
            for folder in sorted(folders) if not any(_covers(p, folder) for p in patterns)]


def _load_hook():
    """share/claude-hooks/code_package_folder.py, loaded by path from this checkout."""
    spec = importlib.util.spec_from_file_location("code_package_folder", _HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _lane_patterns(lane: Mapping) -> list[str]:
    """The paths and globs a lane covers: its path or glob, then each of its owns entries; "." stands for the root."""
    own = [lane[key].strip("/") or "." for key in ("path", "glob") if key in lane]
    return own + [entry.strip("/") or "." for entry in lane.get("owns", [])]


def _covers(pattern: str, folder: str) -> bool:
    """Whether a path or glob covers folder: the root covers all; a path covers itself and what lies below it, at a
    segment boundary; a glob covers a folder whose first segments, as many as the glob has, match it."""
    if pattern == ".":
        return True
    if _GLOB_CHARS.isdisjoint(pattern):
        return folder == pattern or folder.startswith(pattern + "/")
    width = pattern.count("/") + 1
    return fnmatch.fnmatch("/".join(folder.split("/")[:width]), pattern)
