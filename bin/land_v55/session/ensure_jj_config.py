from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def ensure_jj_config(t) -> None:
    """Does nothing. Kept only for loop's v2 caller, v2/codeteam2/team/team_write_launch_script.py, which still
    calls v1.ensure_jj_config(t) on every launch. Delete it once loop's jj removal stops that call."""
