from __future__ import annotations

from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.record import git_stdout
from dan.landing.folders.require_own_paths_unmoved import require_own_paths_unmoved
from dan.landing.folders.set_row_members import set_row_members
from dan.landing.folders.set_source import set_source
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.landing.folders.zone_record import zone_record
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_patches_unchanged(ports: LandingPorts, team: Team, rec: dict, row: dict) -> bool:
    record_set = set_source(ports, team, rec)
    if record_set is None or record_set["name"] != row.get("set"):
        return False
    members, unjoined = set_row_members(ports, team, record_set, row)
    if not unjoined <= members <= {f"{member['zone']}:{member['wo']}" for member in record_set["members"]}:
        return False
    from_folder = unjoined | {f"{rec['zone']}:{rec['wo']}"}
    owners = []
    for patch in row["patches"]:
        label, _, recorded = patch.rpartition("@")
        if label not in from_folder:
            _require_joined_held(ports, team, rec, row, label, recorded)
            continue
        member = _unchanged_member(ports, team, rec, row, label, recorded)
        if member is None:
            return False
        owners.append(member)
    tree = Path(rec["tree"])
    require_own_paths_unmoved(ports, team, tree, row["commit"], tool_check_base(ports, team, tree), owners)
    return True


def _unchanged_member(
    ports: LandingPorts, team: Team, rec: dict, row: dict, label: str, recorded: str
) -> dict | None:
    member = read_json(ports.files, team.wo_file(label.partition(":")[2]))
    if member is None:
        return None
    tree = Path(member["tree"])
    if own_patch_hash(ports, team, tree, tool_check_base(ports, team, tree)) != recorded:
        return None
    head = git_stdout(ports, tree, "rev-parse", "HEAD")
    if not _holds(ports, rec, head):
        old = _pinned(row, label)
        raise RuntimeError(f"{label}'s current commit {head} is not in {rec['tree']}"
                           + (f"; the row was checked at {old}" if old else ""))
    return member


def _require_joined_held(ports: LandingPorts, team: Team, rec: dict, row: dict, label: str, recorded: str) -> None:
    zone, _, wo = label.partition(":")
    checked = tool_check_rows(ports, team, wo)
    if not checked or checked[-1].get("own_patch") != recorded:
        raise RuntimeError(f"{label} has joined and its newest tool-check row is not for the own patch {recorded}")
    record = zone_record(ports, team, zone, wo) or read_record(
        ports.files, team.wo_file(wo).with_suffix(".landed.json"), {})
    tip, pin = record.get("joined_tip"), _pinned(row, label)
    if not any(commit and _holds(ports, rec, commit) for commit in (tip, pin)):
        raise RuntimeError(f"{label} has joined and {rec['tree']} holds neither its joined tip "
                           f"{tip or '(none recorded)'} nor its checked commit {pin or '(none recorded)'}")


def _pinned(row: dict, label: str) -> str | None:
    return next((pin.rpartition("@")[2] for pin in row.get("pins", []) if pin.rpartition("@")[0] == label), None)


def _holds(ports: LandingPorts, rec: dict, commit: str) -> bool:
    held = git(ports, rec["tree"], "merge-base", "--is-ancestor", commit, "HEAD", check=False)
    if held.returncode not in (0, 1):
        raise RuntimeError(f"git merge-base --is-ancestor {commit} HEAD exited {held.returncode} in {rec['tree']}: "
                           f"{held.stderr.strip()}")
    return held.returncode == 0
