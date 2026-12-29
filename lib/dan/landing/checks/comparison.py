from __future__ import annotations

from functools import partial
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
from dan.landing.checks.base_mark import base_mark
from dan.landing.checks.base_result import base_result
from dan.landing.checks.failure_names import failure_names
from dan.landing.checks.jin_again import jin_again
from dan.landing.checks.jin_base_run import jin_base_run
from dan.landing.checks.placed_ids import placed_ids
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.checks.trial_holds import TrialHolds
from dan.landing.records.record_failure import record_failure
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _rerun(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    run = checks_failures.rerun_g7_steps(ports, team, folder, rec, entries)
    return checks_failures.failing_entries(entries, run)


def base_run(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> tuple[list[dict], bool]:
    """The G7 failures that do not fail the same way on the base, each marked by base_mark with what the base
    showed for it."""
    comparable = placed_ids(ports, team, folder, rec)
    publication_reset.reset_landing(ports, team, rec, folder)
    answered: set[str] = set()
    run = checks_failures.rerun_g7_steps(ports, team, folder, rec, comparable, answered) if comparable else []
    ran = [row for row in run if row["step"] not in answered]
    matched = checks_failures.failing_entries(comparable, ran, exact=True)
    if matched:
        ports.emit(f"G7 on the base: {failure_names(matched)} fail there too")
    passing = [entry for entry in rec["g7_failures"] if entry not in matched]
    for entry in passing:
        entry.pop("base", None)
        entry.pop("base_failed", None)
        base_mark(entry, entry in comparable, answered, ran)
    return passing, True


def off_path_failure(
    ports: LandingPorts, team: Team, rec: dict, folder: Path, step: str, unowned: list[str], placeless: list[str],
    *, base_lines: list[str] | None = None,
) -> None:
    """Compare failures on the base, then remove one landing group at a time."""
    again = None
    if jin2(team.m):
        passing, backed = jin_base_run(ports, team, rec, folder, [*unowned, *placeless], base_lines=base_lines)
        again = partial(jin_again, ports, team, rec)
    else:
        passing, backed = base_run(ports, team, rec, folder)
    if not passing:
        checks_off_path.off_path_no_new_failure(ports, team, rec, folder, step, backed, unowned)
        return
    if not backed:
        publication_reset.reset_landing(ports, team, rec, folder)
    members = landing_membership.landing_members(rec)
    if "batch" not in rec:
        _send_back(ports, team, [rec], passing, phrase=base_result(passing))
        checks_owed.file_placeless(ports, team, rec)
        return
    groups = _groups(members)
    runs = _one_out(ports, team, rec, folder, step, passing, groups, again=again)
    if runs is None:
        return
    because = f"G7: {failure_names(passing)} fail with the batch and {base_result(passing)}"
    for member in members:
        landing_holds.hold_squash(ports, team, member["change_id"], because)
    record_failure(ports, team, members, "combined-tests", because, [failure_names(passing)])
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
        f"G7 batch {ids}: {failure_names(passing)} fail with the batch and {base_result(passing)}, and {why}. "
        f"The batch stays backed out and each member is held until released: codeteam-land {team.manifest} land-hold "
        f"<change> --release.{named}",
    )
    ports.emit(f"held batch {ids}: {why}; orc told")


def _one_out(
    ports: LandingPorts,
    team: Team,
    rec: dict,
    folder: Path,
    step: str,
    passing: list[dict] | list[str],
    groups: list[list[dict]],
    *, again=None,
) -> list[str] | None:
    """Exclude holds and their partners from every trial, then remove one eligible group at a time."""
    holds = TrialHolds(ports, team, landing_membership.landing_members(rec))
    runs = []
    for group in groups:
        out = [member["change_id"] for member in group]
        if skipped := holds.skipped_run(out):
            runs.append(skipped)
            continue
        rest = [member for member in holds.eligible if member["change_id"] not in out]
        where, landed = landing_assemble.land_batch(
            ports, team, [m["change_id"] for m in rest], zones={m["change_id"]: m["zone"] for m in rest}
        )
        if landed is None or not ports.git_history.changed_paths(str(team.repo), landed["base"], landed["position"]):
            if landed is not None:
                publication_reset.reset_landing(ports, team, landed, where)
            runs.append(f"without {', '.join(out)}: nothing landed")
            continue
        try:
            failed = again(where, passing) if again else _rerun(ports, team, where, rec, passing)
        except ToolFault:
            publication_reset.reset_landing(ports, team, landed, where)
            raise
        if not failed:
            _send_back(ports, team, group, passing)
            holds.send_partners_back(ports, team)
            landing_waiting.wait_for_verdict(
                ports, team, None if "batch" in landed else landed["change_id"], landed, where, step
            )
            return None
        publication_reset.reset_landing(ports, team, landed, where)
        runs.append(f"without {', '.join(out)}: {failure_names(failed)} still fail")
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


def _send_back(
    ports: LandingPorts, team: Team, group: list[dict], passing: list[dict] | list[str], *,
    phrase: str = "pass without it",
) -> None:
    for member in group:
        coordinator = folders_coordinators.zone_coordinator(team, member["zone"])
        approval_storage.drop_approval(ports, team, member["zone"], member["commit"])
        reason = (
            f"{member['change_id']} failed at G7 off the traced path: {failure_names(passing)} fail with it and "
            f"{phrase}; it comes back to the zone with the same change ID to fix and squash again"
        )
        team.notify(coordinator, "REQUEST", reason)
        record_failure(ports, team, [member], "combined-tests", reason, [failure_names(passing)],
                       report_fault=member is group[0])
        ports.emit(f"failed {member['change_id']}: {failure_names(passing)} {phrase}; back to zone/{member['zone']}")
