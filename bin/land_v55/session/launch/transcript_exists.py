from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def transcript_exists(sid) -> bool:
    return any((host.Path.home() / ".claude" / "projects").glob(f"*/{sid}.jsonl"))
