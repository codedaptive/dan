from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_batch(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). A failure that does not start `<path>:<line>` and names no missing
    item a member removed (placed_failures) names no place and lies on no squash: each is filed to orc first
    (g7_fix_forward, on the first member's change ID, so it is filed even when every member goes back), and only the
    rest go to failing_members (none: no member fails). When no member fails, the base run decides what happens to
    the batch (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash") and nothing more happens here. Otherwise integration goes back on
    base (reset_batch, which removes LANDING_FILE), each member with failures of its own (failing_members) has its
    approval dropped (drop_approval of its zone, at its landed commit for an old-form record), so land-change --all
    never lands it again unchanged, and goes back to its zone's coordinator with only its own failures; a set partner
    failing_members adds (§17: the set goes back whole) keeps its approval, as its squash did not fail, and is told it
    comes back with its set and which member failed; the rest land again from G6 (reland_rest) and wait for G7 again
    in full on their new tip (SPEC v5.5 §11, What a publish runs)."""
    placed = host.placed_failures(team, rec, failures)
    failing = host.failing_members(team, folder, rec, placed)[0] if placed else {}
    if not failing:
        host.off_path_failure(team, rec, folder, cfg, "land-verdict")
        return
    members = host.landing_members(rec)
    position = host.reset_batch(team, rec, folder, cfg)
    for member in members:
        if member["change_id"] in failing:
            if failing[member["change_id"]]:
                host.drop_approval(team, member["zone"], member["commit"])
            team.notify(host.zone_coordinator(team, member["zone"]), "REQUEST", _told(member, members, failing))
            print(f"failed {member['change_id']}: integration back on {position}; back to zone/{member['zone']}")
    rest = [member for member in members if member["change_id"] not in failing]
    if not rest:
        return
    host.reland_rest(team, rest, cfg)


def _told(member: dict, members: list[dict], failing: dict[str, list[str]]) -> str:
    """What a member going back is told: its own failures, or, for a set partner with none, the set members that
    failed."""
    if failing[member["change_id"]]:
        return (f"{member['change_id']} failed: {'; '.join(failing[member['change_id']])}; it comes back to the zone "
                "with the same change ID to fix and squash again")
    failed = [other["change_id"] for other in members
              if other.get("v55_set") == member["v55_set"] and failing.get(other["change_id"])]
    return (f"{member['change_id']} comes back with its set {member['v55_set']}: {', '.join(failed)} failed at G7; "
            "the set lands again whole once that is fixed and squashed again")

