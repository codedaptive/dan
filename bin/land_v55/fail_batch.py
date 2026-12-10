from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_batch(team: Team, rec: dict, folder: Path, failures: list[str]) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). placed_failures splits the failures: the placed ones go to
    failing_members. The placeless ones rec does not already carry in "g7_placeless" (fresh), and those it carries,
    are owed in OWED_FILE first (off_path_fix_forward with owe_only, uncaught), so a raise in anything after leaves
    them owed; they get no base run, and the next filing files them to orc once each ("A failure that names no place,
    beside a send-back"). When no member fails (none owns a failure inside the cover of its checks, itself or
    through a member of its landing set), the base run decides what happens to the batch, given the failures no
    member matched and fresh (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash"), and nothing more
    happens here. Otherwise integration goes back on base (reset_batch), each member with failures of its own
    (failing_members) has its approval dropped (drop_approval of its zone, at its landed commit for an old-form
    record), so land-change --all never lands it again unchanged, and goes back to its zone's coordinator with only
    its own failures; a set partner failing_members adds with an empty list (§17: the set goes back whole) keeps its
    approval, as its squash did not fail, and is told it comes back with its set and which members failed; the rest
    (neither of those) land again from G6 (reland_rest) and wait for G7 again in full on their new tip (SPEC
    v5.5 §11, What a publish runs), and what is owed is filed when that landing publishes. With no rest, or none of it
    landing again, what is owed is filed now (file_placeless: a failed filing is one stderr line that leaves it and
    the rest owed)."""
    placed, placeless = host.placed_failures(team, rec, failures)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    host.off_path_fix_forward(team, rec, fresh, owe_only=True)
    failing, unowned = host.failing_members(team, folder, rec, placed) if placed else ({}, [])
    if not failing:
        host.off_path_failure(team, rec, folder, "land-verdict", unowned, fresh)
        return
    members = host.landing_members(rec)
    position = host.reset_batch(team, rec, folder)
    for member in members:
        if member["change_id"] in failing:
            if failing[member["change_id"]]:
                host.drop_approval(team, member["zone"], member["commit"])
            team.notify(host.zone_coordinator(team, member["zone"]), "REQUEST", _told(member, members, failing))
            print(f"failed {member['change_id']}: integration back on {position}; back to zone/{member['zone']}")
    rest = [member for member in members if member["change_id"] not in failing]
    if not (rest and host.reland_rest(team, rest)):
        host.file_placeless(team, rec)


def _told(member: dict, members: list[dict], failing: dict[str, list[str]]) -> str:
    """What a member going back is told: its own failures, or, for a set partner with none, the set members that
    failed."""
    if failing[member["change_id"]]:
        return (f"{member['change_id']} failed: {'; '.join(failing[member['change_id']])}; it comes back to the zone "
                "with the same change ID to fix and squash again")
    return (f"{member['change_id']} comes back with its set {member['v55_set']}: "
            + ", ".join(other["change_id"] for other in members
                        if other.get("v55_set") == member["v55_set"] and failing.get(other["change_id"]))
            + " failed at G7; the set lands again whole once that is fixed and squashed again")

