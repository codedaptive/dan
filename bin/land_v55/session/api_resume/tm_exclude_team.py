from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tm_exclude_team(t: Team) -> None:
    """Keep the team's land trees and its trees' build output out of Time Machine (Bob, Q-58; D362). A tree's build
    output is made after the tree is cut, and zone-clean deletes it with its mark, so the hourly sweep marks what
    exists; share/codeteam_tm.py says why."""
    host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_tm
    codeteam_tm.exclude_team(t.root, t.repo)
