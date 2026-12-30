from __future__ import annotations

from dan.landing.records.request_record import request_record
from dan.landing.shared.records import save_record
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_published(ports: LandingPorts, team: Team, row: dict) -> None:
    """Mark each request of the published row, once its publication is read back, and drop its earlier failure."""
    for wo in row.get("wos") or ():
        if found := request_record(ports.files, team.dir / "wo", row["zone"], wo):
            path, record = found
            record.pop("failure", None)
            record["published"] = {
                "state": "published", "step": None, "reason": None,
                "commit": row["commit"], "change_id": row["change_id"], "time": row["time"],
                "read_back": "remote" if checkpoint_remote_reason(team.m)[0] else "local",
            }
            save_record(ports, path, record)
