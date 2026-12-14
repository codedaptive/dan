import json
from collections.abc import Mapping
from pathlib import Path


def seat_mark(ctx, environ: Mapping[str, str]) -> dict | None:
    """The seat's record in the loop's state file when it carries a truthy restart_pending, else None.

    The state file is the loop's Team.state_path: <worktree_root>/team/v2/state.json, keyed by the
    seat's CODETEAM_SESSION. An unreadable state is not a mark: this guard fails open, because it
    must keep work moving.
    """
    try:
        from dan.manifest import reader
        manifest = ctx.ports.files.read_manifest(environ["CODETEAM_MANIFEST"], binary=True)
        root = reader.session_root(manifest)
        state = json.loads(ctx.ports.files.read_text(ctx.expanded(Path(root)) / 'team' / 'v2' / 'state.json'))
        record = state[environ["CODETEAM_SESSION"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(record, dict) or not record.get("restart_pending"):
        return None
    return record
