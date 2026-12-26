"""tool_check_key: the work order key the tool-check command files its findings under."""

from __future__ import annotations

from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.partner_merge_base import partner_merge_base
from dan.landing.land_files import (
    INTEGRATION_FOLDER,
    LANDING_FILE,
)
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def tool_check_key(ports: LandingPorts, team: Team, top: Path, wo: str | None) -> str:
    """The findings key for a check run at top, and the work order its result is recorded under (record_tool_check): wo when it is a non-empty str; else the "wo" of the first work order
    record (land/wo/*.json, in sorted name order) whose "tree" resolves to top, a record that does not parse or lacks
    either key skipped; else, when top is the team's integration folder and the waiting landing record is a JSON
    object, the change ID of its first member (landing_members' approval order), so a check in G7 files under a squash
    that waits for the verdict; else top's folder name."""
    if isinstance(wo, str) and wo:
        return wo
    here = ports.files.resolve(top)
    for path in sorted(ports.files.glob((team.dir / "wo"), "*.json")):
        rec = read_json(ports.files, path)
        if isinstance(rec, dict) and "tree" in rec and "wo" in rec and ports.files.resolve(Path(rec["tree"])) == here:
            return rec["wo"]
    if here == ports.files.resolve((team.root / INTEGRATION_FOLDER)):
        rec = read_json(ports.files, team.dir / LANDING_FILE)
        if isinstance(rec, dict):
            return ports.landing_members(rec)[0]["change_id"]
    return top.name


def tool_check_base(ports: LandingPorts, team: Team, top: Path) -> str:
    here = ports.files.resolve(top)
    base = _work_order_base(ports, team, top, here)
    if base is not None:
        return base
    if here == ports.files.resolve((team.root / INTEGRATION_FOLDER)):
        rec = read_json(ports.files, team.dir / LANDING_FILE)
        if isinstance(rec, dict) and isinstance(rec.get("base"), str):
            return rec["base"]
    return _merge_base(ports, top, team.m.get("base", "main") if team.v55 is True else team.integration)


def _work_order_base(ports: LandingPorts, team: Team, top: Path, here: Path) -> str | None:
    for path in sorted(ports.files.glob(team.dir / "wo", "*.json")):
        rec = read_json(ports.files, path)
        if not isinstance(rec, dict) or "tree" not in rec or ports.files.resolve(Path(rec["tree"])) != here:
            continue
        zone = rec.get("zone")
        if isinstance(zone, str) and zone:
            return _request_base(ports, team, top, zone, rec)
        boundary = rec.get("zone_boundary")
        if isinstance(boundary, str) and boundary:
            return boundary
    return None


def _request_base(ports: LandingPorts, team: Team, top: Path, zone: str, rec: dict) -> str:
    wo = rec.get("wo")
    if not wo or not ports.request_partners(team, zone, wo):
        return partner_merge_base(ports, top, zone, rec) or _guard_base(ports, top)
    base = ports.wuji_base(top)
    if not base:
        raise RuntimeError(f"ccwuji status: cannot read partner merge base for {top}")
    return base


def _guard_base(ports: LandingPorts, top: Path) -> str:
    base = ports.zone_ports().request_base(top)
    if not base:
        raise RuntimeError(f"{top}: the zone guard's request base cannot be read")
    return base


def _merge_base(ports: LandingPorts, top: Path, ref: str) -> str:
    try:
        git = ports.run_tool(["git", "merge-base", "HEAD", ref], cwd=top)
    except OSError as e:
        raise RuntimeError(f"git merge-base HEAD {ref}: {e}") from e
    if git.returncode:
        raise RuntimeError(f"git merge-base HEAD {ref} exited {git.returncode}: {git.stderr.strip()}")
    return git.stdout.strip()
