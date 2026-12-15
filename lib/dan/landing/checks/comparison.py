from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.covers as checks_covers
import dan.landing.checks.failures as checks_failures
import dan.landing.checks.off_path as checks_off_path
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.assemble as landing_assemble
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.waiting as landing_waiting
import dan.landing.publication.reset as publication_reset
from dan.landing.checks.receipts import restore_receipts, work_changes
from dan.landing.records.evidence import ccjin_proven
from dan.manifest.reader import runs_ccjin
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _rerun(ports: LandingPorts, team: Team, folder: Path, rec: dict, entries: list[dict]) -> list[dict]:
    """Compare the named failures on this tip. Keep Jin's output until its failure evidence has been read."""
    restore_receipts(ports.git_history, folder)
    try:
        run = checks_failures.rerun_g7_steps(ports, team, folder, rec, entries)
        return checks_failures.failing_entries(entries, run)
    finally:
        restore_receipts(ports.git_history, folder)


def base_run(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> tuple[list[dict], bool]:
    """The entries of rec["g7_failures"] that do not fail on rec["base"], and whether the landing was backed out.
    On a team that runs ccjin, ccjin's receipts for the base answer first (ccjin_proven: `ccjin proven <base>
    --json`): an entry whose check is proven there passes there. A receipt that records a failure answers nothing
    (SPEC v5.5 §8 step 3, ccjin rule 2), so an entry whose check is failed there, gives any other verdict (for
    example unproven, broken, flaky) or none at all, an entry with check None, and every entry when the answer
    cannot be read, is unanswered. Every entry answered: nothing is backed out or run. Otherwise reset_landing backs
    the landing out to the base (rec's "g7_placeless" owed in OWED_FILE, integration and its folder on it,
    LANDING_FILE removed), rerun_g7_steps runs the unanswered entries there (their failed, broken and uncounted
    flaky checks fresh), and each fails on the base when it fails in that run (failing_entries)."""
    entries = rec["g7_failures"]
    verdicts = (
        {check["check"]: check["verdict"] for check in ccjin_proven(ports, team, rec["base"], folder).get("checks", [])}
        if runs_ccjin(team)
        else {}
    )
    asked = [entry for entry in entries if verdicts.get(entry["check"]) != "proven"]
    ports.emit(
        f"base run: {len(entries) - len(asked)} of {len(entries)} G7 failures answered from ccjin's receipts for "
        f"{rec['base']}"
    )
    if not asked:
        return entries, False
    publication_reset.reset_landing(ports, team, rec, folder)
    again = _rerun(ports, team, folder, rec, asked)
    return [entry for entry in entries if entry not in again], True


def off_path_failure(
    ports: LandingPorts, team: Team, rec: dict, folder: Path, step: str, unowned: list[str], placeless: list[str]
) -> None:
    """cmd_land_verdict has already refused a fail whose record names no failure, so rec["g7_failures"] is non-empty
    here. unowned are the failures no member matched; placeless are the verdict's placeless failures rec did not
    already carry, which fail_landing or fail_batch has already owed in OWED_FILE. base_run says which of
    rec["g7_failures"] pass on the base. Each distinct check of rec["g7_failures"] has its cover members worked out
    first (cover_members, SPEC v5.5 §8 step 3, "On a team that tests through ccjin", rule 3), on the landing tree:
    base_run may reset folder to the base, where the landing's added files are missing and ccjin cannot select them.
    Case 1, none passes on the base (the landing adds no failure): off_path_no_new_failure. Otherwise the landing is
    backed out if base_run did not, and only a squash, or a landing set, with a member in the cover of the passing
    entries' checks may go back; a set partner outside that cover keeps its approval (§17 step 6). Case 2, one squash
    in that cover goes back to its zone, then what is owed is filed (file_placeless: a failed filing is one stderr line and leaves it owed); a batch
    is searched one group out at a time (_one_out), trying only the groups with a member in that cover, and when a
    group's removal clears them the group goes back, a set partner outside that cover keeping its approval (§17 step
    6), and nothing is filed: what is owed waits for the next filing, the landed rest's publish or
    a send-back, hold or refusal. Case 3, a single squash outside that cover, or no group's removal clears them (no
    group qualifies: no one-out runs): the landing stays backed out, each member is held (hold_squash), what is owed
    is filed as in case 2, and orc gets one REQUEST naming the failures, each one-out run's result and each of
    placeless; nothing publishes. Cases 2 and 3 file none of unowned."""
    # The original G7 can leave output even when proven base receipts let us skip the base run.
    restore_receipts(ports.git_history, folder)
    covers = {
        check: checks_covers.cover_members(ports, team, folder, rec, [check])
        for check in dict.fromkeys(entry["check"] for entry in rec["g7_failures"])
    }
    passing, backed = base_run(ports, team, rec, folder)
    if not passing:
        checks_off_path.off_path_no_new_failure(ports, team, rec, folder, step, backed, unowned)
        return
    cover = {change for entry in passing for change in covers[entry["check"]]}
    if not backed:
        publication_reset.reset_landing(ports, team, rec, folder)
    members = landing_membership.landing_members(rec)
    if "batch" not in rec and rec["change_id"] in cover:
        _send_back(ports, team, [rec], passing, cover)
        checks_owed.file_placeless(ports, team, rec)
        return
    groups = (
        [group for group in _groups(members) if any(member["change_id"] in cover for member in group)]
        if "batch" in rec
        else []
    )
    runs = _one_out(ports, team, rec, folder, step, passing, groups, cover)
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
    cover: set[str],
) -> list[str] | None:
    """Case 2 for a batch, backed out already. In landing order, one of groups at a time (a member alone, or a landing
    set whole at its first member's turn, §17): land the batch less the group, rerun the passing entries' steps
    there; when none fails again the group goes back (_send_back: only its members in cover lose their
    approval) and the landed rest waits for a full G7 (None is returned),
    else it is backed out and the next group is tried. Returns each run's result when no group cleared them."""
    members = landing_membership.landing_members(rec)
    runs = []
    for group in groups:
        out = [member["change_id"] for member in group]
        rest = [member for member in members if member["change_id"] not in out]
        # G6 checks for a dirty integration folder before it will merge even the first member.
        restore_receipts(ports.git_history, folder)
        where, landed = landing_assemble.land_batch(
            ports, team, [m["change_id"] for m in rest], zones={m["change_id"]: m["zone"] for m in rest}
        )
        if landed is None or not work_changes(ports, team.repo, landed["base"], landed["position"]):
            if landed is not None:
                publication_reset.reset_landing(ports, team, landed, where)
            runs.append(f"without {', '.join(out)}: nothing landed")
            continue
        again = _rerun(ports, team, where, rec, passing)
        if not again:
            _send_back(ports, team, group, passing, cover)
            landing_waiting.wait_for_verdict(
                ports, team, None if "batch" in landed else landed["change_id"], landed, where, step
            )
            return None
        publication_reset.reset_landing(ports, team, landed, where)
        runs.append(f"without {', '.join(out)}: {_named(again)} still fail")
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


def _send_back(ports: LandingPorts, team: Team, group: list[dict], passing: list[dict], cover: set[str]) -> None:
    """group goes back to its zones (§17 step 6, "Who keeps an approval"): a member in cover (the failure is traced
    to it) has its approval dropped and is told to fix and squash again; a set partner outside cover keeps its
    approval at its commit and is told it comes back with its set and which members failed."""
    traced = [member["change_id"] for member in group if member["change_id"] in cover]
    for member in group:
        coordinator = folders_coordinators.zone_coordinator(team, member["zone"])
        if member["change_id"] not in cover:
            team.notify(
                coordinator,
                "REQUEST",
                f"{member['change_id']} comes back with its set {member['v55_set']}: {', '.join(traced)} "
                f"failed at G7 off the traced path ({_named(passing)}); the set lands again whole once that "
                "is fixed and squashed again",
            )
            ports.emit(f"{member['change_id']} keeps its approval: back with its set to zone/{member['zone']}")
            continue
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
