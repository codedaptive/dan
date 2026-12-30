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
from dan.landing.landing.held_out import held_out
from dan.landing.landing.send_back import send_back
from dan.landing.owners.paths import specific_owner
from dan.landing.records.record_failure import record_failure
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def fail_batch(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """Recheck base failures for fix-forward. Re-stage only members clear of failures, holds and returning partners."""
    failures, base_lines = base_red_filter.drop_base_reds(ports, team, rec, folder, failures)
    if not failures:
        return
    placed, placeless = landing_placement.placed_failures(ports, team, rec, failures)
    failing, unowned = failing_members(ports, team, folder, rec, placed)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    checks_owed.off_path_fix_forward(ports, team, rec, fresh, owe_only=True)
    if not failing:
        checks_comparison.off_path_failure(
            ports, team, rec, folder, "land-verdict", unowned, fresh, base_lines=base_lines
        )
        return
    members = landing_membership.landing_members(rec)
    held, back = held_out(ports, team, members, failing)
    returning = failing.keys() | back.keys()
    position = publication_reset.reset_landing(ports, team, rec, folder)
    rest = []
    for member in members:
        cid = member["change_id"]
        if cid in returning:
            send_back(ports, team, member, members, failing, back, held)
            ports.emit(f"failed {cid}: integration back on {position}; back to zone/{member['zone']}")
        elif cid not in held:
            rest.append(member)
    if not (rest and landing_unapproved.reland_rest(ports, team, rest)):
        checks_owed.file_placeless(ports, team, rec)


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
    (unowned_failure)."""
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
    return (
        {member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned},
        unmatched,
    )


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


def fail_landing(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """Prove failures with failed base receipts afresh at the base. File only those that fail there too for
    fix-forward and route the remaining failures of the single squash as before."""
    failures, base_lines = base_red_filter.drop_base_reds(ports, team, rec, folder, failures)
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
        checks_comparison.off_path_failure(
            ports, team, rec, folder, "land-verdict", unowned, fresh, base_lines=base_lines
        )
        return
    position = publication_reset.reset_landing(ports, team, rec, folder)
    approval_storage.drop_approval(ports, team, rec["zone"], rec["commit"])
    reason = (
        f"{rec['change_id']} failed: {'; '.join(owned[rec['change_id']])}; it comes back to the zone with the "
        "same change ID to fix and squash again"
    )
    team.notify(folders_coordinators.zone_coordinator(team, rec["zone"]), "REQUEST", reason)
    record_failure(ports, team, [rec], "combined-tests", reason, owned[rec["change_id"]])
    ports.emit(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
    checks_owed.file_placeless(ports, team, rec)
