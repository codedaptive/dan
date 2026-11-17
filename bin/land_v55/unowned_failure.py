from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unowned_failure(team: Team, folder: Path, rec: dict, path: str) -> list[str]:
    """The batch members a G7 failure at `path` goes back to when the failing code's zone has no squash in the batch.

    V55-BATCH-1, held for Bob: SPEC v5.5 §8 does not say who such a failure goes back to. This function is the one
    place that holds the interim rule (Orc #4608), and Bob's answer changes only it: every member whose changed
    functions the failing test reaches, that is, whose own changed files include `path`, or whose G7 reach
    (reach over its changed files from rec["base"]: the zones whose tests G7 runs for it) includes the zone that owns
    `path`. When no member reaches it, every member: an unexplained failure never lands. Change IDs in batch order."""
    members = host.landing_members(rec)
    owner = host.owning_zone(team.zones, path, host.in_scope)
    reached = [member["change_id"] for member in members
               if path in member["changed"]
               or (owner is not None and owner in host.reach(team, folder, member["changed"], base=rec["base"]))]
    return reached or [member["change_id"] for member in members]
