from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def in_sparse(path: str, paths: list[str]) -> bool:
    """Whether a repo path lies inside a folder's sparse paths ("." is the whole tree)."""
    return any(p in (".", "") or path == p or path.startswith(p.rstrip("/") + "/") for p in paths)
