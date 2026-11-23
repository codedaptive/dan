from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_landing(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on one landing: integration goes back on base (reset_landing), the squash's approval is dropped
    (drop_approval of its zone, at its landed commit for an old-form record) so land-change --all never lands it again
    unchanged, and it goes back to its zone's coordinator with the failures."""
    position = host.reset_landing(team, rec, folder, cfg)
    host.drop_approval(team, rec["zone"], rec["commit"])
    team.notify(host.zone_coordinator(team, rec["zone"]), "REQUEST",
                f"{rec['change_id']} failed: {'; '.join(failures)}; it comes back to the zone with the same change ID "
                "to fix and squash again")
    print(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
