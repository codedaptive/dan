from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.failures as checks_failures
import dan.landing.checks.off_path as checks_off_path
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.waiting as landing_waiting
import dan.landing.publication.reset as publication_reset
from dan.landing.checks.tool_fault import ToolFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _rerun(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    run, skipped = checks_failures.rerun_g7_steps(ports, team, folder, rec, entries)
    failed = checks_failures.failing_entries(entries, run)
    unresolved = []
    for entry in entries:
        if entry in unresolved:
            continue
        if entry in failed or any((entry["step"], test) in skipped for test in entry["tests"]):
            unresolved.append(entry)
    return unresolved


def base_run(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> tuple[list[dict], bool]:
    entries = rec["g7_failures"]
    publication_reset.reset_landing(ports, team, rec, folder)
    again = _rerun(ports, team, folder, rec, entries)
    return [entry for entry in entries if entry not in again], True


def off_path_failure(
    ports: LandingPorts, team: Team, rec: dict, folder: Path, step: str, unowned: list[str], placeless: list[str]
) -> None:
    """Compare failures on the base, then remove one landing group at a time."""
    passing, backed = base_run(ports, team, rec, folder)
    if not passing:
        checks_off_path.off_path_no_new_failure(ports, team, rec, folder, step, backed, unowned)
        return
    if not backed:
        publication_reset.reset_landing(ports, team, rec, folder)
    members = landing_membership.landing_members(rec)
    if "batch" not in rec:
        _send_back(ports, team, [rec], passing)
        checks_owed.file_placeless(ports, team, rec)
        return
    groups = _groups(members)
    runs = _one_out(ports, team, rec, folder, step, passing, groups)
    if runs is None:
        return
    kind = "batch" if "batch" in rec else "landing"
    because = f"G7: {_named(passing)} fail with the {kind} and pass on the base"
    for member in members:
        landing_holds.hold_squash(ports, team, member["change_id"], because)
    checks_owed.file_placeless(ports, team, rec)
    ids = ", ".join(member["change_id"] for member in members)
    why = (
        f"no one squash's removal makes them pass ({'; '.join(runs)})"
        if runs
        else "no squash of it lies in their checks' cover"
    )
    named = f" These name no place and go to orc to fix forward: {'; '.join(placeless)}." if placeless else ""
    team.notify(
        folders_coordinators.zone_coordinator(team, "orc"),
        "REQUEST",
        f"G7 {kind} {ids}: {_named(passing)} fail with the {kind} and pass on the base, and {why}. The {kind} "
        f"stays backed out and each member is held until released: codeteam-land {team.manifest} land-hold "
        f"<change> --release.{named}",
    )
    ports.emit(f"held {kind} {ids}: {why}; orc told")


def _one_out(
    ports: LandingPorts,
    team: Team,
    rec: dict,
    folder: Path,
    step: str,
    passing: list[dict],
    groups: list[list[dict]],
) -> list[str] | None:
    """Case 2 for a batch, backed out already. In landing order, one of groups at a time (a member alone, or a landing
    set whole at its first member's turn, §17): land the batch less the group, rerun the passing entries' steps
    there; when none fails again the group goes back (_send_back) and the landed rest waits for a full G7 (None is returned),
    else it is backed out and the next group is tried. Returns each run's result when no group cleared them."""
    members = landing_membership.landing_members(rec)
    runs = []
    for group in groups:
        out = [member["change_id"] for member in group]
        rest = [member for member in members if member["change_id"] not in out]
        where, landed = landing_assemble.land_batch(
            ports, team, [m["change_id"] for m in rest], zones={m["change_id"]: m["zone"] for m in rest}
        )
        if landed is None or not ports.git_history.changed_paths(str(team.repo), landed["base"], landed["position"]):
            if landed is not None:
                publication_reset.reset_landing(ports, team, landed, where)
            runs.append(f"without {', '.join(out)}: nothing landed")
            continue
        try:
            again = _rerun(ports, team, where, rec, passing)
        except ToolFault:
            publication_reset.reset_landing(ports, team, landed, where)
            raise
        if not again:
            _send_back(ports, team, group, passing)
            landing_waiting.wait_for_verdict(
                ports, team, None if "batch" in landed else landed["change_id"], landed, where, step
            )
            return None
        publication_reset.reset_landing(ports, team, landed, where)
        runs.append(f"without {', '.join(out)}: {_named(again)} still fail or were skipped")
    return runs


def _groups(members: list[dict]) -> list[list[dict]]:
    groups = []
    for member in members:
        name = member.get("v55_set")
        if name is None:
            groups.append([member])
        elif all(group[0].get("v55_set") != name for group in groups):
            groups.append([other for other in members if other.get("v55_set") == name])
    return groups


def _send_back(ports: LandingPorts, team: Team, group: list[dict], passing: list[dict]) -> None:
    for member in group:
        coordinator = folders_coordinators.zone_coordinator(team, member["zone"])
        approval_storage.drop_approval(ports, team, member["zone"], member["commit"])
        team.notify(
            coordinator,
            "REQUEST",
            f"{member['change_id']} failed at G7 off the traced path: {_named(passing)} fail with it and pass "
            "without it; it comes back to the zone with the same change ID to fix and squash again",
        )
        ports.emit(f"failed {member['change_id']}: {_named(passing)} pass without it; back to zone/{member['zone']}")


def _named(entries: list[dict]) -> str:
    return "; ".join(", ".join(entry["tests"]) or entry["check"] or entry["step"] for entry in entries)
