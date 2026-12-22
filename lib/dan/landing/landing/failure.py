from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.base_red_filter as base_red_filter
import dan.landing.checks.comparison as checks_comparison
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.attribution as landing_attribution
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.placement as landing_placement
import dan.landing.landing.unapproved as landing_unapproved
import dan.landing.publication.reset as publication_reset
from dan.landing.findings.fix_forward import fix_forward
from dan.landing.owners.paths import fix_forward_owner, specific_owner
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def fail_batch(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """Prove failures with failed base receipts afresh at the base. File only those that fail there too for
    fix-forward and route the rest of the batch as before."""
    failures = base_red_filter.drop_base_reds(ports, team, rec, folder, failures)
    if not failures:
        return
    placed, placeless = landing_placement.placed_failures(ports, team, rec, failures)
    failing, unowned = failing_members(ports, team, folder, rec, placed)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    checks_owed.off_path_fix_forward(ports, team, rec, fresh, owe_only=True)
    if not failing:
        checks_comparison.off_path_failure(ports, team, rec, folder, "land-verdict", unowned, fresh)
        return
    members = landing_membership.landing_members(rec)
    position = publication_reset.reset_landing(ports, team, rec, folder)
    for member in members:
        if member["change_id"] in failing:
            if failing[member["change_id"]]:
                approval_storage.drop_approval(ports, team, member["zone"], member["commit"])
            team.notify(
                folders_coordinators.zone_coordinator(team, member["zone"]), "REQUEST", _told(member, members, failing)
            )
            ports.emit(f"failed {member['change_id']}: integration back on {position}; back to zone/{member['zone']}")
    rest = [member for member in members if member["change_id"] not in failing]
    if not (rest and landing_unapproved.reland_rest(ports, team, rest)):
        checks_owed.file_placeless(ports, team, rec)


def _told(member: dict, members: list[dict], failing: dict[str, list[str]]) -> str:
    """What a member going back is told: its own failures, or, for a set partner with none, the set members that
    failed."""
    if failing[member["change_id"]]:
        return (
            f"{member['change_id']} failed: {'; '.join(failing[member['change_id']])}; it comes back to the zone "
            "with the same change ID to fix and squash again"
        )
    return (
        f"{member['change_id']} comes back with its set {member['v55_set']}: "
        + ", ".join(
            other["change_id"]
            for other in members
            if other.get("v55_set") == member["v55_set"] and failing.get(other["change_id"])
        )
        + " failed at G7; the set lands again whole once that is fixed and squashed again"
    )


def failing_members(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, failures: list[str]
) -> tuple[dict[str, list[str]], list[str]]:
    """The G7 failures of a landing by the member each goes back to (SPEC v5.5 §8 step 3): {change_id: [failure, ...]}
    in batch order, each member's failures in the order given, and the failures no member matched. A failure that
    names a missing item (missing_name) goes first to each member whose diff removes a line holding that name
    (removed_name_members), whichever zone owns the failing file; such a failure may name no place (placed_failures
    counts it placed, and says where the other placeless ones go). Any other failure
    `<path>:<line> ...` goes to the member whose zone is its path's specific owner (specific_owner); when the path has
    none or that zone has no squash in the landing, to the members whose changed lines lie on its path
    (unowned_failure).
    A member with failures of its own brings each batch member with the same "v55_set" (its landing set, §17: the set
    goes back whole) into the first list with an empty failure list."""
    members = landing_membership.landing_members(rec)
    by_zone = {member["zone"]: member["change_id"] for member in members}
    owned: dict[str, list[str]] = {}
    unmatched = []
    for failure in failures:
        change_ids = _routed(ports, team, folder, rec, by_zone, failure)
        if not change_ids:
            unmatched.append(failure)
        for change_id in change_ids:
            owned.setdefault(change_id, []).append(failure)
    _add_partners(members, owned)
    return (
        {member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned},
        unmatched,
    )


def _add_partners(members: list[dict], owned: dict[str, list[str]]) -> None:
    """Give each member sharing a "v55_set" with a member in owned an entry in owned, empty when it has none."""
    sets = {member["v55_set"] for member in members if member["change_id"] in owned and "v55_set" in member}
    for member in members:
        if member.get("v55_set") in sets:
            owned.setdefault(member["change_id"], [])


def _routed(
    ports: LandingPorts, team: Team, folder: Path, rec: dict, by_zone: dict[str, str], failure: str
) -> list[str]:
    """The change IDs the name, owner and path routes pick for failure, before the cover rule."""
    name = landing_attribution.missing_name(failure)
    change_ids = landing_attribution.removed_name_members(ports, team, rec, name) if name else []
    if change_ids:
        return change_ids
    owner = specific_owner(ports, team, failure.split(":", 1)[0])
    return (
        [by_zone[owner]] if owner in by_zone else landing_placement.unowned_failure(ports, team, folder, rec, failure)
    )


def g7_fix_forward(ports: LandingPorts, team: Team, rec: dict, where: str | None, failure: str) -> str:
    """File a G7 failure of the landing rec that goes back to no squash, and return the finding's id. With where
    (`<path>:<line>`), no squash changes a line on its path, it fails on the base too and the landing publishes
    (off_path_fix_forward), and it goes to the path's fix-forward owner (fix_forward_owner: orc when no zone holds it or
    zones tie). With where None, the failure names no place and no
    removed item, so it lies on no squash: it goes to orc, filed at where "G7". Either way it is filed by "G7" in
    findings/<first member's change ID>.json (a batch record has no change ID of its own) with the fields
    change_finding writes, holds nothing, and the owner's coordinator gets one REQUEST starting `FIX-FORWARD <id> |`,
    so Team.notify logs it and finding-drop can withdraw it. An open G7 finding for the same failure (a G7 rerun's
    verdict) is the answer instead: no row and no message.
    The same failure is the same where, or, for a placeless one, where "G7" and the same what."""
    owner = "orc" if where is None else fix_forward_owner(ports, team, where.rsplit(":", 1)[0])
    members = landing_membership.landing_members(rec)
    if where is None:
        why = (
            f"G7 failure that names no place: {failure} | It lies on no squash, so nothing goes back for it and it "
            "holds nothing"
        )
    else:
        why = (
            f"{where} failed in G7: {failure} | No squash in the landing changes a line on its path and it fails "
            "on the base too, so nothing goes back and the landing lands through G8"
        )
    fid, created = fix_forward(
        ports, team, by="G7", key=members[0]["change_id"], commit=members[0]["commit"],
        owner=owner, where=where, what=failure,
        why=f"landing {', '.join(member['change_id'] for member in members)} | {why}",
    )
    if not created:
        return fid
    if where is None:
        ports.emit(f"placeless G7 failure ({failure}): to zone/orc as {fid}")
    else:
        ports.emit(f"no squash in the batch lies on {where}'s path: back to zone/{owner} as {fid}")
    return fid


def fail_landing(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """Prove failures with failed base receipts afresh at the base. File only those that fail there too for
    fix-forward and route the remaining failures of the single squash as before."""
    failures = base_red_filter.drop_base_reds(ports, team, rec, folder, failures)
    if not failures:
        return
    placed, placeless = landing_placement.placed_failures(ports, team, rec, failures)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    checks_owed.off_path_fix_forward(ports, team, rec, fresh, owe_only=True)
    if jin2(team.m):
        owned = {rec["change_id"]: placed} if placed else {}
        unowned = []
    else:
        owned, unowned = failing_members(ports, team, folder, rec, placed) if placed else ({}, [])
    if rec["change_id"] not in owned:
        checks_comparison.off_path_failure(ports, team, rec, folder, "land-verdict", unowned, fresh)
        return
    position = publication_reset.reset_landing(ports, team, rec, folder)
    approval_storage.drop_approval(ports, team, rec["zone"], rec["commit"])
    team.notify(
        folders_coordinators.zone_coordinator(team, rec["zone"]),
        "REQUEST",
        f"{rec['change_id']} failed: {'; '.join(owned[rec['change_id']])}; it comes back to the zone with the "
        "same change ID to fix and squash again",
    )
    ports.emit(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
    checks_owed.file_placeless(ports, team, rec)
