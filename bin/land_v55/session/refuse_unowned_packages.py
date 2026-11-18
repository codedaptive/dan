from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def refuse_unowned_packages(t: Team) -> None:
    """cmd_init's refusal of a manifest with a code package folder under no lane's path (R-41 item 1): exit with
    unowned_packages' lines, one per folder, before init writes anything; return when every package has a lane."""
    lines = host.unowned_packages(t.repo, t.base, t.lane_specs)
    if lines:
        host.sys.exit("\n".join(lines))
