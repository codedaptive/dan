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
    (unowned_failure), and to the second list when none does (off_path_failure runs it on the base; file_placeless
    files it when it fails there too, with the publish or when no member lands again)."""
    members = host.landing_members(rec)
    by_zone = {member["zone"]: member["change_id"] for member in members}
    owned: dict[str, list[str]] = {}
    unmatched = []
    for failure in failures:
        name = host.missing_name(failure)
        change_ids = host.removed_name_members(team, rec, name) if name else []
        if not change_ids:
            owner = host.specific_owner(team, failure.split(":", 1)[0])
            change_ids = [by_zone[owner]] if owner in by_zone else host.unowned_failure(team, folder, rec, failure)
        if not change_ids:
            unmatched.append(failure)
        for change_id in change_ids:
            owned.setdefault(change_id, []).append(failure)
    return ({member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned},
            unmatched)
