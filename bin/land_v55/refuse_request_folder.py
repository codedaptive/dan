from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def refuse_request_folder(rec: dict, what: str) -> None:
    """Refuse a git step on a v5.5 request folder: it has no branch of its own."""
    if "workspace" in rec:
        host.die(f"{rec['wo']} is a v5.5 request folder: {what}")
