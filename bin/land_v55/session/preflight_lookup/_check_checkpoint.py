from __future__ import annotations

import json

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_check_git: object


def _check_checkpoint(worktree: str, run: _Runner) -> None:
    # Checkpoint exits 0 when fresh and 3 when not, with JSON either way; any other answer is no answer.
    rc, out, err = run(["codegraph", "checkpoint", "--json", worktree])
    try:
        checkpoint = json.loads(out) if rc in (0, 3) else None
    except json.JSONDecodeError:
        checkpoint = None
    if checkpoint is None:
        _check_git(worktree, run)
        raise _Unusable("codegraph checkpoint gave no JSON" if rc in (0, 3)
                        else f"codegraph checkpoint exited {rc}: {err.splitlines()[0] if err else ''}")
    pending = checkpoint.get("pending") or 0
    if pending > 0 or not checkpoint.get("fresh"):
        raise _Unusable(f"not fresh: {pending} files pending" if pending > 0 else "not fresh")
