from __future__ import annotations

from pathlib import Path

from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def request_record(ports: LandingPorts, team: Team, zone: str, wo: str) -> tuple[Path, dict] | None:
    """The zone's joined or landed record of the request wo, with its file: live, else retired, else landed."""
    if wo in (".", "..") or "/" in wo or "\\" in wo:
        return None
    live = team.wo_file(wo)
    for path in (live, live.with_suffix(".retired.json"), live.with_suffix(".landed.json")):
        try:
            record = read_record(ports.files, path, None)
        except (OSError, ValueError):
            continue
        if (
            isinstance(record, dict)
            and record.get("wo") == wo
            and record.get("zone") == zone
            and record.keys() & {"joined", "landed_commit"}
        ):
            return path, record
    return None
