"""append_findings: add rows to findings/<f>.json under the team's findings lock, the rows built from what is there."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def append_findings(team: Team, f: str, build) -> list[dict]:
    """Under FindingsLock, load findings/<f>.json, call build with a copy of its rows, append the rows build returns,
    save, and return those rows. build runs under the lock, so ids it numbers from the rows it got (<f>#<len+k>) are
    unique. No rows, no write. A raise from load or build propagates with nothing saved.

    Any caller that loads codeteam-land can use it: bin/codeteam's plan_check can load bin/codeteam-land as a module
    and call land.append_findings(land.Team(t.manifest, create=False), wo, build)."""
    with host.FindingsLock(team):
        items = host.load_findings(team, f)
        rows = build(list(items))
        if rows:
            host.save_findings(team, f, items + rows)
        return rows
