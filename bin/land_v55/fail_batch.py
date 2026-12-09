from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_batch(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). placed_failures splits the failures: the placed ones go to
    failing_members. When no member fails, the base run decides what happens to the batch, given the failures no
    member matched and the placeless ones (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash"), and
    nothing more happens here. Otherwise integration goes back on base (reset_batch, which owes rec's "g7_placeless" in OWED_FILE,
    then removes LANDING_FILE), each
    member with failures of its own (failing_members) has its approval dropped (drop_approval of its zone, at its
    landed commit for an old-form record), so land-change --all never lands it again unchanged, and goes back to its
    zone's coordinator with only its own failures; the rest land again from G6 (reland_rest) and wait for G7 again in
    full on their new tip (SPEC v5.5 §11, What a publish runs). The placeless ones get no base run ("A failure that
    names no place, beside a send-back"): only those rec does not already carry in "g7_placeless" (fresh, once each)
    go on, as rec's own are owed by the reset; fresh ride on the relanded record, filed to orc when it publishes;
    with no rest, or none of it landing again, they and the owed ones are filed to orc now (off_path_fix_forward; a
    failed filing is one stderr line and leaves them owed)."""
    placed, placeless = host.placed_failures(team, rec, failures)
    carried = rec.get("g7_placeless", [])
    fresh = [p for p in dict.fromkeys(placeless) if p not in carried]
    failing, unowned = host.failing_members(team, folder, rec, placed) if placed else ({}, [])
    if not failing:
        host.off_path_failure(team, rec, folder, cfg, "land-verdict", unowned + fresh)
        return
    members = host.landing_members(rec)
    position = host.reset_batch(team, rec, folder, cfg)
    for member in members:
        if member["change_id"] in failing:
            host.drop_approval(team, member["zone"], member["commit"])
            team.notify(host.zone_coordinator(team, member["zone"]), "REQUEST",
                        f"{member['change_id']} failed: {'; '.join(failing[member['change_id']])}; it comes back to "
                        "the zone with the same change ID to fix and squash again")
            print(f"failed {member['change_id']}: integration back on {position}; back to zone/{member['zone']}")
    rest = [member for member in members if member["change_id"] not in failing]
    if not (rest and host.reland_rest(team, rest, cfg, placeless=fresh)):
        try:
            host.off_path_fix_forward(team, rec, fresh)
        except Exception as e:
            print(f"placeless G7 failures not filed: {e}", file=host.sys.stderr)

