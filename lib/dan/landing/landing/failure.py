from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.comparison as checks_comparison
import dan.landing.checks.covers as checks_covers
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.attribution as landing_attribution
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.placement as landing_placement
import dan.landing.landing.unapproved as landing_unapproved
import dan.landing.publication.reset as publication_reset
from dan.landing.findings.store import append_findings
from dan.landing.owners.paths import fix_forward_owner, specific_owner
from dan.landing.review.findings import all_findings
from dan.landing.shared.commands import now
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def fail_batch(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). placed_failures splits the failures: the placed ones go to
    failing_members. The placeless ones rec does not already carry in "g7_placeless" (fresh), and those it carries,
    are owed in OWED_FILE first (off_path_fix_forward with owe_only, uncaught), so a raise in anything after leaves
    them owed; they get no base run, and the next filing files them to orc once each ("A failure that names no place,
    beside a send-back"). When no member fails (none owns a failure inside the cover of its checks, itself or
    through a member of its landing set), the base run decides what happens to the batch, given the failures no
    member matched and fresh (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash"), and nothing more
    happens here. Otherwise integration goes back on base (reset_landing), each member with failures of its own
    (failing_members) has its approval dropped (drop_approval of its zone, at its landed commit for an old-form
    record), so land-change --all never lands it again unchanged, and goes back to its zone's coordinator with only
    its own failures; a set partner failing_members adds with an empty list (§17: the set goes back whole) keeps its
    approval, as its squash did not fail, and is told it comes back with its set and which members failed; the rest
    (neither of those) land again from G6 (reland_rest) and wait for G7 again in full on their new tip (SPEC
    v5.5 §11, What a publish runs), and what is owed is filed when that landing publishes. With no rest, or none of it
    landing again, what is owed is filed now (file_placeless: a failed filing is one stderr line that leaves it and
    the rest owed)."""
    placed, placeless = landing_placement.placed_failures(ports, team, rec, failures)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    checks_owed.off_path_fix_forward(ports, team, rec, fresh, owe_only=True)
    failing, unowned = failing_members(ports, team, folder, rec, placed) if placed else ({}, [])
    if not failing and jin2(team.m):
        team.notify(
            team.c("orchestrator", "orc"), "NOTE", f"G7 failed; batch held for attribution: {rec.get('result_ids', [])}"
        )
        return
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
    Whichever route picks them, only the members in the cover of the failure's checks keep it (cover_members, rule 3
    of "On a team that tests through ccjin"), and a landing set's member keeps it when any member with its "v55_set"
    is in that cover (the set is blamed when any member's diff touches it, SPEC v5.5 §8 step 3). A failure's checks
    are those of the rec["g7_failures"] entries one of whose tests it names, else every entry's check; a record with
    no entries names no check, which rules out no member. A failure no member keeps goes to the second list: traced
    to no squash, off_path_failure runs it on the base (file_placeless files it when it fails there too, with the
    publish or when no member lands again).
    A member with failures of its own brings each batch member with the same "v55_set" (its landing set, §17: the set
    goes back whole) into the first list with an empty failure list."""
    members = landing_membership.landing_members(rec)
    by_zone = {member["zone"]: member["change_id"] for member in members}
    entries = rec.get("g7_failures") or []
    covers: dict[tuple, list[str]] = {}
    owned: dict[str, list[str]] = {}
    unmatched = []
    for failure in failures:
        change_ids = _routed(ports, team, folder, rec, by_zone, failure)
        if change_ids and not jin2(team.m):
            checks = _checks(entries, failure)
            if checks not in covers:
                covers[checks] = checks_covers.cover_members(ports, team, folder, rec, list(checks))
            change_ids = _kept(members, change_ids, covers[checks])
        if not change_ids:
            unmatched.append(failure)
        for change_id in change_ids:
            owned.setdefault(change_id, []).append(failure)
    _add_partners(members, owned)
    return (
        {member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned},
        unmatched,
    )


def _kept(members: list[dict], change_ids: list[str], covered: list[str]) -> list[str]:
    """The routed change_ids in the cover, or whose landing set ("v55_set") has a member in it."""
    sets = {member["v55_set"] for member in members if member["change_id"] in covered and "v55_set" in member}
    in_set = {member["change_id"] for member in members if member.get("v55_set") in sets}
    return [change_id for change_id in change_ids if change_id in covered or change_id in in_set]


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


def _checks(entries: list[dict], failure: str) -> tuple[str | None, ...]:
    named = [entry["check"] for entry in entries if any(test in failure for test in entry["tests"])]
    return tuple(dict.fromkeys(named or [entry["check"] for entry in entries] or [None]))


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
    place = where or "G7"
    members = landing_membership.landing_members(rec)
    key = members[0]["change_id"]
    existing = []

    def build(items: list[dict]) -> list[dict]:
        existing.extend(
            f["id"]
            for f in all_findings(team, ports=ports)
            if f.get("by") == "G7"
            and f.get("state") == "open"
            and f.get("where") == place
            and (where is not None or f.get("what") == failure)
        )
        if existing:
            return []
        return [
            {
                "id": f"{key}#{len(items) + 1}",
                "time": now(ports),
                "by": "G7",
                "also": [],
                "feature": key,
                "change_id": key,
                "commit": members[0]["commit"],
                "wos": [],
                "zone": owner,
                "where": place,
                "severity": 2,
                "kind": "test",
                "what": failure,
                "belongs": "",
                "state": "open",
                "fixed_by": None,
                "closed": None,
                "reason": None,
            }
        ]

    rows = append_findings(ports, team, key, build)
    if not rows:
        ports.emit(f"{where or failure}: fix-forward {existing[0]} is open for it; no second fix-forward is sent")
        return existing[0]
    fid = rows[0]["id"]
    m = f"codeteam-land {team.manifest}"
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
    team.notify(
        folders_coordinators.zone_coordinator(team, owner),
        "REQUEST",
        f"FIX-FORWARD {fid} | zone {owner} | landing {', '.join(member['change_id'] for member in members)} | "
        f"{why}; it is fixed forward in the zone's next squash: {m} squash {owner} --fixes {fid}. "
        f"Not real: {m} finding-drop {fid} --reason <why>.",
    )
    if where is None:
        ports.emit(f"placeless G7 failure ({failure}): to zone/orc as {fid}")
    else:
        ports.emit(f"no squash in the batch lies on {where}'s path: back to zone/{owner} as {fid}")
    return fid


def fail_landing(ports: LandingPorts, team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """G7 fail on one squash (SPEC v5.5 §8 step 3), routed as a batch's is. placed_failures splits the failures:
    the placed ones go to failing_members. The placeless ones rec does not already carry in "g7_placeless" (fresh),
    and those it carries, are owed in OWED_FILE first (off_path_fix_forward with owe_only, uncaught), so a raise in
    anything after leaves them owed; the next filing files them to orc once each ("A failure that names no place,
    beside a send-back"). When the squash owns no failure (its zone is no failure's path's specific owner and its
    changed lines lie on no such failure's path, or it lies outside the cover of the failure's checks), or no failure names a place, the base run decides, given the
    failures no member matched and fresh (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash").
    Otherwise integration goes back on base (reset_landing), the squash's approval is dropped (drop_approval of its
    zone, at its landed commit for an old-form record) so land-change --all never lands it again unchanged, and it
    goes back to its zone's coordinator with the failures it owns; nothing is left to land again, so what is owed is
    filed now (file_placeless: a failed filing is one stderr line that leaves it and the rest owed)."""
    if jin2(team.m):
        owned = {rec["change_id"]: failures}
    else:
        placed, placeless = landing_placement.placed_failures(ports, team, rec, failures)
        carried = rec.get("g7_placeless", [])
        fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
        checks_owed.off_path_fix_forward(ports, team, rec, fresh, owe_only=True)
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
