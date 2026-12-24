from __future__ import annotations

from pathlib import Path

import dan.landing.folders.membership as folders_membership
from dan.landing.folders.changes import live_cwd_pid
from dan.landing.folders.retirement import gone_workspace
from dan.landing.shared.commands import die
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_live_leads(ports: LandingPorts, team: Team, name: str, records: list[dict]) -> dict[str, list[str]]:
    partners = {rec["wo"]: folders_membership.request_partners(ports, team, rec["zone"], rec["wo"])
                for rec in records}
    lines = [line for rec in records
             if partners[rec["wo"]]
             and ports.files.is_dir(Path(rec["tree"]))
             and not gone_workspace(ports, Path(rec["tree"]))
             and (line := _lead_line(ports, rec))]
    if lines:
        die(ports, f"set {name}: refused, nothing moved: a live lead works in a request it would release; "
                   "rerun once it hands back\n" + "\n".join(lines))
    return partners


def _lead_line(ports: LandingPorts, rec: dict) -> str | None:
    try:
        pid = live_cwd_pid(ports, Path(rec["tree"]))
    except ProcessError as error:
        return f"{rec['wo']} {rec['tree']} (lsof could not be read: {error})"
    return None if pid is None else f"{rec['wo']} {rec['tree']} (pid {pid})"
