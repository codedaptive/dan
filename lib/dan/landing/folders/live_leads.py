from __future__ import annotations

from pathlib import Path

import dan.landing.folders.membership as folders_membership
from dan.landing.folders.live_cwd_pids import live_cwd_pids
from dan.landing.folders.retirement import gone_workspace
from dan.landing.shared.commands import die
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_live_leads(ports: LandingPorts, team: Team, name: str, records: list[dict]) -> dict[str, list[str]]:
    partners = {}
    for rec in records:
        started = ports.clock.monotonic()
        partners[rec["wo"]] = folders_membership.request_partners(ports, team, rec["zone"], rec["wo"])
        elapsed = ports.clock.monotonic() - started
        ports.emit(f"set {name}: {rec['wo']} queried in {elapsed:.1f}s")
    lines = _lead_lines(ports, [rec for rec in records
                                if partners[rec["wo"]]
                                and ports.files.is_dir(Path(rec["tree"]))
                                and not gone_workspace(ports, Path(rec["tree"]))])
    if lines:
        die(ports, f"set {name}: refused, nothing moved: a live lead works in a request it would release; "
                   "rerun once it hands back\n" + "\n".join(lines))
    return partners


def _lead_lines(ports: LandingPorts, candidates: list[dict]) -> list[str]:
    if not candidates:
        return []
    try:
        pids = live_cwd_pids(ports, [Path(rec["tree"]) for rec in candidates])
    except ProcessError as error:
        return [f"{rec['wo']} {rec['tree']} (lsof could not be read: {error})" for rec in candidates]
    return [f"{rec['wo']} {rec['tree']} (pid {pid})" for rec in candidates
            if (pid := pids[Path(rec["tree"])]) is not None]
