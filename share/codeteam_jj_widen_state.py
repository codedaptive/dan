"""widen_state: a jj request folder's widen record path and the record a widen would write now (its own files, the
team manifest's digest and the folder's working-copy commit), for codeteam_jj.widen_needed and for jj_widen_request
(share/codeteam_jj_widen_request.py), which writes that record after a widen succeeds."""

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
    """None when folder is not a jj request folder: it has no .jj entry, is too shallow to have a team root at
    parents[2] (the team layout <team root>/wo/<zone>/<name>), or its land record <team root>/land/wo/<name>.json
    does not exist. Else the widen record's path, <folder>/.jj/codeteam-widen.json, and the record now:
    {"own_files": codeteam_own_files on the land record, sorted (jj log snapshots, so an uncommitted own edit
    counts), "manifest": the sha256 hex digest of the file os.environ["CODETEAM_MANIFEST"] names (as codeteam_manifest_path gives it), or None when that
    variable is unset or empty or the file cannot be read, "commit": the folder's working-copy commit id}. The record
    now is None when the land record cannot be read as a JSON object, codeteam_own_files returns None, jj cannot
    start, or the commit id cannot be read. All three are in the record because the paths a widen adds come from the
    own files, from the manifest, and from the working-copy commit (its file list and the test sources the widen
    reads there)."""
    folder = Path(folder)
    if not (folder / ".jj").exists() or len(folder.parents) < 3:
        return None
    land = folder.parents[2] / "land" / "wo" / f"{folder.name}.json"
    if not land.exists():
        return None
    own = _own_files(folder, land)
    # After _own_files: its jj log has just snapshotted the working copy, so the commit read here includes every edit.
    commit = None if own is None else _commit(folder)
    return folder / ".jj" / _RECORD, ({"own_files": own, "manifest": _manifest_digest(), "commit": commit}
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


def _manifest_digest() -> str | None:
    manifest = host.codeteam_manifest_path(os.environ)
    if not manifest:
        return None
    try:
        return hashlib.sha256(Path(manifest).read_bytes()).hexdigest()
    except OSError:
        return None
