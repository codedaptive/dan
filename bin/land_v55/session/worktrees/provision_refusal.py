from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def provision_refusal(launch_dir: Path) -> str | None:
    """Why provision_claude must leave launch_dir alone, or None when it may provision it: the folder does not
    exist."""
    if not launch_dir.is_dir():
        return f"{launch_dir} does not exist; .claude not provisioned"
    return None
