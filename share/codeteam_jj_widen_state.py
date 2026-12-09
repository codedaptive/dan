"""widen_state: a request folder's widen record path and the record a widen would write now (its own files, the team
manifest's digest and the folder's commit), for a jj request folder and for a ccwuji (git) one, for
codeteam_jj.widen_needed and for jj_widen_request (share/codeteam_jj_widen_request.py), which writes that record after
a widen succeeds."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# Loaded by path, like codeteam_jj itself: share/ may be off sys.path.
_own_spec = importlib.util.spec_from_file_location("codeteam_jj_widen_state_own_files",
                                                   Path(__file__).resolve().with_name("codeteam_own_files.py"))
_own_module = importlib.util.module_from_spec(_own_spec)
_own_spec.loader.exec_module(_own_module)

_RECORD = "codeteam-widen.json"


def widen_state(folder) -> tuple[Path, dict | None] | None:
    """None when folder is not a request folder: it is too shallow to have a team root at parents[2] (the team layout
    <team root>/wo/<zone>/<name>), its land record <team root>/land/wo/<name>.json does not exist, or it has neither a
    .jj entry nor a .git file reading "gitdir: <git dir>" (a relative git dir is taken from folder). Else the widen
    record's path and the record now: {"own_files", "manifest": the sha256 hex digest of the file
    os.environ["CODETEAM_MANIFEST"] names (as codeteam_manifest_path gives it), or None when that variable is unset or
    empty or the file cannot be read, "commit"}.

    A jj folder's record is <folder>/.jj/codeteam-widen.json; its own_files are codeteam_own_files on the land record
    (it reads no tree, so it always answers None, and a jj folder's record now is always None) and its commit is the
    working-copy commit id. A ccwuji folder's record is <git dir>/codeteam-widen.json; its own_files are the sorted
    unique paths that `git log --name-only --format= HEAD --not <the land record's zone_boundary, else its base>
    <its merge_parents[1:]>` (the files the request's own commits changed: a set member's partner side never counts;
    merge_parents that is missing or not a list of strings adds no commit), `git diff --name-only HEAD` and `git
    ls-files --others --exclude-standard` (untracked, not ignored) list, and its commit is `git rev-parse HEAD`. The
    record now is None when the land record cannot be read as a JSON object, the own files cannot be read, a jj or git
    read fails or cannot start, or the commit id is empty. All three are in the record because the paths a widen adds
    come from the own files, from the manifest, and from the commit (its file list and the test sources the widen
    reads there)."""
    folder = Path(folder)
    if len(folder.parents) < 3:
        return None
    land = folder.parents[2] / "land" / "wo" / f"{folder.name}.json"
    if (folder / ".jj").exists():
        if not land.exists():
            return None
        own = _own_files(folder, land)
        commit = None if own is None else _commit(folder)
        return folder / ".jj" / _RECORD, ({"own_files": own, "manifest": _manifest_digest(), "commit": commit}
                                          if commit else None)
    git_dir = _git_dir(folder)
    if git_dir is None or not land.exists():
        return None
    own = _git_own_files(folder, land)
    commit = None if own is None else (_git(folder, "rev-parse", "HEAD") or "").strip()
    return git_dir / _RECORD, ({"own_files": own, "manifest": _manifest_digest(), "commit": commit}
                               if commit else None)


def _own_files(folder: Path, land: Path) -> list[str] | None:
    try:
        record = json.loads(land.read_text())
        return _own_module.codeteam_own_files(folder, record) if isinstance(record, dict) else None
    except (OSError, ValueError):
        return None


def _commit(folder: Path) -> str | None:
    try:
        log = subprocess.run(["jj", "log", "-R", str(folder), "--ignore-working-copy", "--no-graph", "-r", "@",
                              "-T", "commit_id"], cwd=folder, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL)
    except OSError:
        return None
    if log.returncode != 0:
        return None
    return log.stdout.strip() or None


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
    reference = (record.get("zone_boundary") or record.get("base")) if isinstance(record, dict) else None
    if not isinstance(reference, str):
        return None
    parents = record.get("merge_parents")
    partners = parents[1:] if isinstance(parents, list) and all(isinstance(p, str) for p in parents) else []
    # merge_parents[1:] are partner zones, never own (as codeteam_own_files bounds a jj folder, SPEC v5.5 §17).
    reads = (("log", "--name-only", "--format=", "HEAD", "--not", reference, *partners),
             ("diff", "--name-only", "HEAD"), ("ls-files", "--others", "--exclude-standard"))
    files = set()
    for args in reads:
        listed = _git(folder, *args)
        if listed is None:
            return None
        files.update(listed.splitlines())
    return sorted(files - {""})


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
