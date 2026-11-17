from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def failing_members(team: Team, folder: Path, rec: dict, failures: list[str]) -> dict[str, list[str]]:
    """The G7 failures of a batch by the member each goes back to (SPEC v5.5 §8 step 3), {change_id: [failure, ...]}
    in batch order, each member's failures in the order given. A failure `<path>:<line> ...` goes to the member whose
    zone owns its path (owning_zone); when no member's zone does, to the members unowned_failure names."""
    members = host.landing_members(rec)
    by_zone = {member["zone"]: member["change_id"] for member in members}
    owned: dict[str, list[str]] = {}
    for failure in failures:
        path = failure.split(":", 1)[0]
        owner = host.owning_zone(team.zones, path, host.in_scope)
        for change_id in [by_zone[owner]] if owner in by_zone else host.unowned_failure(team, folder, rec, path):
            owned.setdefault(change_id, []).append(failure)
    return {member["change_id"]: owned[member["change_id"]] for member in members if member["change_id"] in owned}
