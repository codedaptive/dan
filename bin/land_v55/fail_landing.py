from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_landing(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on one squash (SPEC v5.5 §8 step 3), routed as a batch's is. placed_failures splits the failures:
    the placed ones go to failing_members. When the squash owns no failure (its zone is no failure's path's specific
    owner and its changed lines lie on no such failure's path), or no failure names a place, the base run decides,
    given the failures no member matched and the placeless ones (off_path_failure: SPEC v5.5 §11, "A G7 failure
    traced to no squash"). Otherwise integration goes back on base (reset_landing), the squash's approval is dropped
    (drop_approval of its zone, at its landed commit for an old-form record) so land-change --all never lands it again
    unchanged, and it goes back to its zone's coordinator with the failures it owns; nothing is left to land again,
    so the placeless ones, and those rec carries in "g7_placeless", are filed to orc now, once each
    (off_path_fix_forward; SPEC v5.5 §11, "A failure that names no place, beside a send-back")."""
    placed, placeless = host.placed_failures(team, rec, failures)
    owned, unowned = host.failing_members(team, folder, rec, placed) if placed else ({}, [])
    if rec["change_id"] not in owned:
        host.off_path_failure(team, rec, folder, cfg, "land-verdict", unowned + placeless)
        return
    position = host.reset_landing(team, rec, folder, cfg)
    host.drop_approval(team, rec["zone"], rec["commit"])
    team.notify(host.zone_coordinator(team, rec["zone"]), "REQUEST",
                f"{rec['change_id']} failed: {'; '.join(owned[rec['change_id']])}; it comes back to the zone with the "
                "same change ID to fix and squash again")
    print(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
    host.off_path_fix_forward(team, rec, placeless)
