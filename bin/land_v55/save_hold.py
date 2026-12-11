"""save_hold: record a hold on a squash in HOLDS_FILE (land-hold, back-out --hold)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_hold(team: Team, change_id: str, zone: str, because: str) -> None:
    """Record a hold on change_id in HOLDS_FILE: its zone, who held it (CODETEAM_SESSION, else "?"), when and why,
    replacing any hold already recorded for it. Prints `<change_id>: held (<because>)`."""
    holds = host.squash_holds(team)
    holds[change_id] = {"zone": zone, "by": host.os.environ.get("CODETEAM_SESSION", "?"), "at": host.now(),
                        "because": because}
    host.save_record(team.dir / host.HOLDS_FILE, holds)
    print(f"{change_id}: held ({because})")
