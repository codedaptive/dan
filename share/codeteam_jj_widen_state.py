"""widen_state: a ccwuji request folder's widen record path and the record a widen would write now (its own files,
the team manifest's digest and the folder's commit), for codeteam_jj.widen_needed and for jj_widen_request
(share/codeteam_jj_widen_request.py), which writes that record after a widen succeeds."""

import hashlib
import json
import os
from pathlib import Path
import subprocess

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_RECORD = "codeteam-widen.json"


def widen_state(folder) -> tuple[Path, dict | None] | None:
    """None when folder is not a request folder: it is too shallow to have a team root at parents[2] (the team layout
    <team root>/wo/<zone>/<name>), its land record <team root>/land/wo/<name>.json does not exist, or it has no .git
    file reading "gitdir: <git dir>" (a relative git dir is taken from folder). Else the widen record's path,
    <git dir>/codeteam-widen.json, and the record now: {"own_files", "manifest": the sha256 hex digest of the file
    os.environ["CODETEAM_MANIFEST"] names (as codeteam_manifest_path gives it), or None when that variable is unset or
    empty or the file cannot be read, "commit"}.

    Its own_files are the sorted unique paths that `git log --name-only --format= HEAD --not <the land record's
    zone_boundary, else its base> <its merge_parents[1:]>` (the files the request's own commits changed: a set
    member's partner side never counts; merge_parents that is missing or not a list of strings adds no commit), `git
    diff --name-only HEAD` and `git ls-files --others --exclude-standard` (untracked, not ignored) list, and its commit
    is `git rev-parse HEAD`. The record now is None when the land record cannot be read as a JSON object, a git read
    fails or cannot start, or the commit id is empty. All three are in the record because the paths a widen adds come
    from the own files, from the manifest, and from the commit (its file list and the test sources the widen reads
    there)."""
    folder = Path(folder)
    if len(folder.parents) < 3:
        return None
    land = folder.parents[2] / "land" / "wo" / f"{folder.name}.json"
    git_dir = _git_dir(folder)
    if git_dir is None or not land.exists():
        return None
    own = _git_own_files(folder, land)
    commit = None if own is None else (_git(folder, "rev-parse", "HEAD") or "").strip()
    return git_dir / _RECORD, ({"own_files": own, "manifest": _manifest_digest(), "commit": commit}
                               if commit else None)


def _git_dir(folder: Path) -> Path | None:
    """The git dir a ccwuji request folder's .git file names, or None when .git is not a file of that form."""
    try:
        text = (folder / ".git").read_text()
    except (OSError, ValueError):
        return None
    if not text.startswith("gitdir:"):
        return None
    return folder / text.removeprefix("gitdir:").strip()


def _git_own_files(folder: Path, land: Path) -> list[str] | None:
    try:
        record = json.loads(land.read_text())
    except (OSError, ValueError):
        return None
    boundary = (record.get("zone_boundary") or record.get("base")) if isinstance(record, dict) else None
    if not isinstance(boundary, str):
        return None
    parents = record.get("merge_parents")
    partners = parents[1:] if isinstance(parents, list) and all(isinstance(p, str) for p in parents) else []
    reads = (("log", "--name-only", "--format=", "HEAD", "--not", _own_base(folder, record, boundary), *partners),
             ("diff", "--name-only", "HEAD"), ("ls-files", "--others", "--exclude-standard"))
    files = set()
    for args in reads:
        listed = _git(folder, *args)
        if listed is None:
            return None
        files.update(listed.splitlines())
    return sorted(files - {""})


def _own_base(folder: Path, record: dict, boundary: str) -> str:
    if "joined" in record:
        return boundary
    zone = record.get("zone")
    if not isinstance(zone, str) or not zone:
        zone = folder.parents[0].name
    ref = f"refs/heads/zone/{zone}"
    merge = (_git(folder, "merge-base", "HEAD", ref) or "").strip()
    if not merge or merge == boundary:
        return boundary
    if _git_code(folder, "merge-base", "--is-ancestor", "HEAD", ref) == 0:
        return boundary
    if (_git_code(folder, "merge-base", "--is-ancestor", boundary, "HEAD") == 0
            and _git_code(folder, "merge-base", "--is-ancestor", boundary, merge) == 1):
        return boundary
    return merge


def _git_code(folder: Path, *args: str) -> int | None:
    try:
        return subprocess.run([host.GIT, "-C", str(folder), *args], capture_output=True,
                              stdin=subprocess.DEVNULL).returncode
    except OSError:
        return None


def _git(folder: Path, *args: str) -> str | None:
    """The stdout of `git -C <folder> <args>`, or None when it exits non-zero or cannot start."""
    try:
        result = subprocess.run([host.GIT, "-C", str(folder), *args], capture_output=True, text=True,
                                stdin=subprocess.DEVNULL)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


def _manifest_digest() -> str | None:
    manifest = host.codeteam_manifest_path(os.environ)
    if not manifest:
        return None
    try:
        return hashlib.sha256(Path(manifest).read_bytes()).hexdigest()
    except OSError:
        return None
