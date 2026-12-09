from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_landing(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on one squash (SPEC v5.5 §8 step 3), routed as a batch's is. A failure that does not start
    `<path>:<line>` and names no missing item the squash removed (placed_failures) names no place and lies on no
    squash: each is filed to orc first (g7_fix_forward), and the rest go to failing_members. When the squash owns no failure (its zone is no failure's path's specific owner and its
    changed lines lie on no such failure's path; each such failure is filed to fix forward too), or no failure names a
    place, under jj the landing publishes as it stands (publish_landing, G8: which reads the review again and refuses,
    exit 3, a squash sent back, withdrawn or reworked after it landed), and under history "ccwuji" the base run decides
    (off_path_failure: SPEC v5.5 §11, "A G7 failure traced to no squash"). Otherwise integration goes back on base
    (reset_landing), the squash's approval is dropped (drop_approval of its zone, at its landed commit for an old-form
    record) so land-change --all never lands it again unchanged, and it goes back to its zone's coordinator with the
    failures it owns."""
    placed = host.placed_failures(team, rec, failures)
    owned = host.failing_members(team, folder, rec, placed)[0] if placed else {}
    if rec["change_id"] not in owned:
        if host.codeteam_jj.history() == "ccwuji":
            host.off_path_failure(team, rec, folder, cfg, "land-verdict")
        else:
            host.publish_landing(team, rec["change_id"], rec, folder, cfg)
        return
    position = host.reset_landing(team, rec, folder, cfg)
    host.drop_approval(team, rec["zone"], rec["commit"])
    team.notify(host.zone_coordinator(team, rec["zone"]), "REQUEST",
                f"{rec['change_id']} failed: {'; '.join(owned[rec['change_id']])}; it comes back to the zone with the "
                "same change ID to fix and squash again")
    print(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
