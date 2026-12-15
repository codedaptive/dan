from __future__ import annotations

import json

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
from dan.landing.folders.guards import require_v55
from dan.paths.landing import receipt_path
from dan.landing.land_files import (
    DRAIN_CHECK,
    LANDING_FILE,
    SETS_FILE,
)
from dan.landing.shared.commands import GATE, git
from dan.landing.shared.records import open_records
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def drain_items(ports: LandingPorts, team: Team) -> list[dict]:
    """What still holds the team from its quiet point (SPEC v5.5 §11 step 2), as {"kind", "name", "zone"} dicts in
    kind order: each request folder not joined, each squash out, each landing in flight, each landing set open, and
    each zone whose branch is not at the base's commit and is either not descended from it or ahead of it by more than
    receipt-only changes, or whose diff from the base cannot be read. Reads only."""
    return [
        *_requests(ports, team),
        *_squashes(ports, team),
        *_landings(ports, team),
        *_sets(ports, team),
        *_zones(ports, team),
    ]


def _item(kind: str, name: str, zone: str | None) -> dict:
    return {"kind": kind, "name": name, "zone": zone}


def _requests(ports: LandingPorts, team):
    # open_records already leaves out .landed and .retired records; a "joined" key marks a folder joined (§11 step 2).
    return [
        _item("request", rec.get("wo") or path.stem, rec.get("zone"))
        for path, rec in open_records(ports, team)
        if "joined" not in rec
    ]


def _squashes(ports: LandingPorts, team):
    found = [
        (zone, landing_integration.zone_squash(ports, team, zone)) for zone in folders_coordinators.v55_zones(team)
    ]
    return [_item("squash", change, zone) for zone, change in found if change]


def _landings(ports: LandingPorts, team):
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        return []
    return [
        _item("landing", member["change_id"], member.get("zone"))
        for member in landing_membership.landing_members(json.loads(ports.files.read_text(path)))
    ]


def _sets(ports: LandingPorts, team):
    # Read directly: zone_set answers for one zone, not for the sets.
    path = team.dir / SETS_FILE
    return (
        [_item("set", name, None) for name in json.loads(ports.files.read_text(path))]
        if is_file(path, ports=ports)
        else []
    )


def _commit(ports: LandingPorts, team, branch):
    # The branch's commit, or "" when git has no such branch: ccwuji keeps zone/<zone> branches.
    read = git(ports, team.repo, "rev-parse", "--verify", "-q", f"refs/heads/{branch}^{{commit}}", check=False)
    return read.stdout.strip() if read.returncode == 0 else ""


def _receipts_only(ports: LandingPorts, team, base, commit):
    # True when commit descends from base and the net diff base..commit changes only receipt files (validation/jin/
    # and .jin/ at the repo root, receipt_path's rule): such a zone holds nothing to publish. A diff git could not
    # read is not quiet.
    if git(ports, team.repo, "merge-base", "--is-ancestor", base, commit, check=False).returncode != 0:
        return False
    # --no-renames: a rename lists its source too, so code moved into a receipt folder still counts as code.
    diff = git(ports, team.repo, "diff", "--name-only", "--no-renames", base, commit, check=False)
    if diff.returncode != 0:
        return False
    return all(receipt_path(n) for n in diff.stdout.split())


def _zones(ports: LandingPorts, team):
    # A zone is at the base when its commit is the base's commit, or descends from it with only receipt files
    # changed; a zone with no branch holds nothing.
    base = _commit(ports, team, team.m.get("base", "main"))
    commits = [(zone, _commit(ports, team, f"zone/{zone}")) for zone in folders_coordinators.v55_zones(team)]
    return [
        _item("zone", zone, zone)
        for zone, commit in commits
        if commit and commit != base and not (base and not jin2(team.m) and _receipts_only(ports, team, base, commit))
    ]


# The short reason each kind of item is still open (SPEC v5.5 §11 step 2).
_REASONS = {
    "request": "request folder not joined or withdrawn",
    "squash": "squash out, not published or withdrawn",
    "landing": "landing in flight",
    "set": "landing set open",
    "zone": "zone not at the base's commit",
}


def cmd_drain_check(ports: LandingPorts, team, a):
    """`codeteam-land <manifest> drain-check [--json]` (SPEC v5.5 §11 step 2): name each item that still holds the
    team from its quiet point, one line each (with --json, {"open": [item, ...]}). Read only: the team's land/ folder is
    never made or changed. Exits 0 when nothing is open and GATE (3) when something is."""
    require_v55(ports, DRAIN_CHECK, team)
    items = drain_items(ports, team)
    if a.json:
        ports.emit(json.dumps({"open": items}))
    else:
        for item in items:
            zone = f" (zone {item['zone']})" if item["zone"] else ""
            ports.emit(f"{item['kind']} {item['name']}{zone}: {_REASONS[item['kind']]}")
    if items:
        raise SystemExit(GATE)
