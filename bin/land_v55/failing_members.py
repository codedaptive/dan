from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def failing_members(team: Team, folder: Path, rec: dict,
                    failures: list[str]) -> tuple[dict[str, list[str]], list[str]]:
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
    members = host.landing_members(rec)
    by_zone = {member["zone"]: member["change_id"] for member in members}
    entries = rec.get("g7_failures") or []
    covers: dict[tuple, list[str]] = {}
    owned: dict[str, list[str]] = {}
    unmatched = []
    for failure in failures:
        change_ids = _routed(team, folder, rec, by_zone, failure)
        if change_ids:
            checks = _checks(entries, failure)
            if checks not in covers:
                covers[checks] = host.cover_members(team, folder, rec, list(checks))
            change_ids = _kept(members, change_ids, covers[checks])
        if not change_ids:
            unmatched.append(failure)
        for change_id in change_ids:
            owned.setdefault(change_id, []).append(failure)
    _add_partners(members, owned)
    return ({member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned},
            unmatched)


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


def _routed(team: Team, folder: Path, rec: dict, by_zone: dict[str, str], failure: str) -> list[str]:
    """The change IDs the name, owner and path routes pick for failure, before the cover rule."""
    name = host.missing_name(failure)
    change_ids = host.removed_name_members(team, rec, name) if name else []
    if change_ids:
        return change_ids
    owner = host.specific_owner(team, failure.split(":", 1)[0])
    return [by_zone[owner]] if owner in by_zone else host.unowned_failure(team, folder, rec, failure)


def _checks(entries: list[dict], failure: str) -> tuple[str | None, ...]:
    named = [entry["check"] for entry in entries if any(test in failure for test in entry["tests"])]
    return tuple(dict.fromkeys(named or [entry["check"] for entry in entries] or [None]))
