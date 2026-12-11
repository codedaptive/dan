from __future__ import annotations

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_json: object


def _check_status(worktree: str, run: _Runner) -> None:
    status = _json(["codegraph", "status", "--json", worktree], run)
    state, other = (status.get("index") or {}).get("state"), status.get("worktreeMismatch")
    for bad, reason in ((not status.get("initialized"), "no index"),
                        (status.get("rebuildInProgress"), "a rebuild is running"),
                        (other, f"index belongs to another tree: {other}"),
                        (state != "complete", f"index state {state}")):
        if bad:
            raise _Unusable(reason)
