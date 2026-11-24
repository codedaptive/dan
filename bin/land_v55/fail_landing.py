from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_landing(team: Team, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on one squash (SPEC v5.5 §8 step 3), routed as a batch's is. Each failure must start `<path>:<line>`;
    one that does not: exit 2 and nothing changes. When the squash's changed lines lie on no failure's path
    (failing_members; each such failure is filed to fix forward by g7_fix_forward), the landing publishes as it stands
    (publish_landing, G8). Otherwise integration goes back on base (reset_landing) and the squash goes back to its
    zone's coordinator with the failures on its path."""
    unparsed = [failure for failure in failures if not host.re.match(r"[^\s:]+:\d+", failure)]
    if unparsed:
        host.die(f"land-verdict fail: each --failure starts <path>:<line>, not: {'; '.join(unparsed)}", host.CONFLICT)
    owned = host.failing_members(team, folder, rec, failures)[0]
    if rec["change_id"] not in owned:
        host.publish_landing(team, rec["change_id"], rec, folder, cfg)
        return
    position = host.reset_landing(team, rec, folder, cfg)
    team.notify(host.zone_coordinator(team, rec["zone"]), "REQUEST",
                f"{rec['change_id']} failed: {'; '.join(owned[rec['change_id']])}; it comes back to the zone with the "
                "same change ID to fix and squash again")
    print(f"failed {rec['change_id']}: integration back on {position}; back to zone/{rec['zone']}")
