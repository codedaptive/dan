"""widen_state: a jj request folder's widen record path and its own files now, for codeteam_jj.widen_needed and for
jj_widen_request (share/codeteam_jj_widen_request.py), which writes that record after a widen succeeds."""

import importlib.util
import json
from pathlib import Path

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# Loaded by path, like codeteam_jj itself: share/ may be off sys.path.
_own_spec = importlib.util.spec_from_file_location("codeteam_jj_widen_state_own_files",
                                                   Path(__file__).resolve().with_name("codeteam_own_files.py"))
_own_module = importlib.util.module_from_spec(_own_spec)
_own_spec.loader.exec_module(_own_module)

_RECORD = "codeteam-widen.json"


def widen_state(folder) -> tuple[Path, list[str] | None] | None:
    """None when folder is not a jj request folder: it has no .jj entry, is too shallow to have a team root at
    parents[2] (the team layout <team root>/wo/<zone>/<name>), or its land record <team root>/land/wo/<name>.json
    does not exist. Else the widen record's path, <folder>/.jj/codeteam-widen.json, and the request's own files now:
    codeteam_own_files on the land record, sorted (jj log snapshots, so an uncommitted own edit counts), or None when
    the land record cannot be read as a JSON object, codeteam_own_files returns None or jj cannot start."""
    folder = Path(folder)
    if not (folder / ".jj").exists() or len(folder.parents) < 3:
        return None
    land = folder.parents[2] / "land" / "wo" / f"{folder.name}.json"
    if not land.exists():
        return None
    return folder / ".jj" / _RECORD, _own_files(folder, land)


def _own_files(folder: Path, land: Path) -> list[str] | None:
    try:
        record = json.loads(land.read_text())
        return _own_module.codeteam_own_files(folder, record) if isinstance(record, dict) else None
    except (OSError, ValueError):
        return None
