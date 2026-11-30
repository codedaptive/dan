from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def provision_refusal(launch_dir: Path) -> str | None:
    """Why provision_claude must leave launch_dir alone, or None when it may provision it: the folder does not
    exist, or it is a jj workspace (.jj) whose .claude is not codeteam's, since jj would snapshot anything added
    there into the workspace's working-copy commit."""
    d = launch_dir / ".claude"
    if not launch_dir.is_dir():
        return f"{launch_dir} does not exist; .claude not provisioned"
    if (launch_dir / ".jj").is_dir() and d.exists() and not host.ours(d):
        return f"{d} is the workspace's own; left as it is, jj would snapshot links added there"
    return None
