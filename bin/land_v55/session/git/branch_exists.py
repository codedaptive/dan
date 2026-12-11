from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def branch_exists(repo, name) -> bool:
    return host.git(repo, "rev-parse", "--verify", "--quiet",
               f"refs/heads/{name}", check=False).returncode == 0
