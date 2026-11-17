from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_batch(team: Team, change: str | None, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). Each failure must start `<path>:<line>`; one that does not: exit 2
    and nothing changes. Otherwise integration goes back on base (reset_batch, which removes LANDING_FILE), each
    failing member (failing_members) goes back to its zone's coordinator with only its own failures, and the rest
    land again (land_batch: skips and conflicts as at G6). When a failure may hide their result (g7_masked) they wait
    for G7 again (wait_for_verdict); otherwise they are published at once (_publish_rest)."""
    unparsed = [failure for failure in failures if not host.re.match(r"[^\s:]+:\d+", failure)]
    if unparsed:
        what = f"land-verdict {change}" if change else "land-verdict"
        host.die(f"{what} fail: each --failure starts <path>:<line>, not: {'; '.join(unparsed)}", host.CONFLICT)
    failing = host.failing_members(team, folder, rec, failures)
    members = host.landing_members(rec)
    position = host.reset_batch(team, rec, folder, cfg)
    for member in members:
        if member["change_id"] in failing:
            team.notify(host.zone_coordinator(team, member["zone"]), "REQUEST",
                        f"{member['change_id']} failed: {'; '.join(failing[member['change_id']])}; it comes back to the "
                        "zone with the same change ID to fix and squash again")
            print(f"failed {member['change_id']}: integration back on {position}; back to zone/{member['zone']}")
    rest = [member for member in members if member["change_id"] not in failing]
    if not rest:
        return
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg)
    if landed is None:
        return
    if host.g7_masked(team, folder, landed, failures):
        host.wait_for_verdict(team, landed.get("change_id"), landed, folder, cfg, "land-verdict")
        print(f"G7 again for {' '.join(m['change_id'] for m in host.landing_members(landed))}: a failing test's zone "
              "is reached by them too")
        return
    _publish_rest(team, rest, landed, folder, cfg)


def _publish_rest(team: Team, rest: list[dict], landed: dict, folder: Path, cfg: Path) -> None:
    """G8 for the members landed again (§8 step 3: the rest lands through G8): each keeps the no_build label it had in
    the failed batch, the record is saved in LANDING_FILE and published (publish_batch, or publish_landing when one
    landed)."""
    labels = {member["change_id"]: member["no_build"] for member in rest if "no_build" in member}
    for member in host.landing_members(landed):
        if member["change_id"] in labels:
            member["no_build"] = labels[member["change_id"]]
    host.save_record(team.dir / host.LANDING_FILE, landed)
    if "batch" in landed:
        host.publish_batch(team, None, landed, folder, cfg)
    else:
        host.publish_landing(team, landed["change_id"], landed, folder, cfg)
