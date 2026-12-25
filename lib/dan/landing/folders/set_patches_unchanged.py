from __future__ import annotations

from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.record import git_stdout
from dan.landing.folders.set_row_members import set_row_members
from dan.landing.folders.set_source import set_source
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_patches_unchanged(ports: LandingPorts, team: Team, rec: dict, row: dict) -> bool:
    record_set = set_source(ports, team, rec)
    if record_set is None or record_set["name"] != row.get("set"):
        return False
    members, unjoined = set_row_members(ports, team, record_set, row)
    if members != unjoined:
        return False
    for patch in row["patches"]:
        label, _, recorded = patch.rpartition("@")
        member = read_json(ports.files, team.wo_file(label.partition(":")[2]))
        if member is None:
            return False
        tree = Path(member["tree"])
        if own_patch_hash(ports, team, tree, tool_check_base(ports, team, tree)) != recorded:
            return False
        _require_held(ports, rec, row, label, git_stdout(ports, tree, "rev-parse", "HEAD"))
    return True


def _require_held(ports: LandingPorts, rec: dict, row: dict, label: str, head: str) -> None:
    held = git(ports, rec["tree"], "merge-base", "--is-ancestor", head, "HEAD", check=False)
    if held.returncode == 0:
        return
    if held.returncode != 1:
        raise RuntimeError(f"git merge-base --is-ancestor {head} HEAD exited {held.returncode} in {rec['tree']}: "
                           f"{held.stderr.strip()}")
    old = next((pin.rpartition("@")[2] for pin in row.get("pins", []) if pin.rpartition("@")[0] == label), None)
    raise RuntimeError(f"{label}'s current commit {head} is not in {rec['tree']}"
                       + (f"; the row was checked at {old}" if old else ""))
