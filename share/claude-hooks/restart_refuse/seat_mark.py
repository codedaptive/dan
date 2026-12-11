import json
import tomllib
from collections.abc import Mapping
from pathlib import Path


def seat_mark(environ: Mapping[str, str]) -> dict | None:
    """The seat's record in the loop's state file when it carries a truthy restart_pending, else None.

    The state file is the loop's Team.state_path: <worktree_root>/team/v2/state.json, keyed by the
    seat's CODETEAM_SESSION. An unreadable state is not a mark: this guard fails open, because it
    must keep work moving.
    """
    try:
        with open(environ["CODETEAM_MANIFEST"], "rb") as f:
            manifest = tomllib.load(f)
        root = manifest["worktree_root"] if "worktree_root" in manifest else f"~/devlop/{manifest['product']}-team"
        state = json.loads((Path(root).expanduser() / "team" / "v2" / "state.json").read_text())
        record = state[environ["CODETEAM_SESSION"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(record, dict) or not record.get("restart_pending"):
        return None
    return record
