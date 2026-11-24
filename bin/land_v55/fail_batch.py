from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fail_batch(team: Team, change: str | None, rec: dict, folder: Path, failures: list[str], cfg: Path) -> None:
    """G7 fail on a batch (SPEC v5.5 §8 step 3). Each failure must start `<path>:<line>`; one that does not: exit 2
    and nothing changes. Otherwise integration goes back on base (reset_batch, which removes LANDING_FILE), each
    failing member (failing_members) has its approval dropped (drop_approval of its zone, at its landed commit for an
    old-form record), so land-change --all never lands it again unchanged, and goes back to its zone's coordinator with
    only its own failures; a set partner failing_members adds (§17: the set goes back whole) keeps its approval, as
    its squash did not fail, and is told it comes back with its set and which member failed; the rest land again (land_batch: skips and conflicts as at G6) and go through G8 at once, with no second G7
    (_publish_rest). A failure no member matched sends nothing more here: unowned_failure has already asked its zone
    to fix it forward."""
    unparsed = [failure for failure in failures if not host.re.match(r"[^\s:]+:\d+", failure)]
    if unparsed:
        what = f"land-verdict {change}" if change else "land-verdict"
        host.die(f"{what} fail: each --failure starts <path>:<line>, not: {'; '.join(unparsed)}", host.CONFLICT)
    failing = host.failing_members(team, folder, rec, failures)[0]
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
    folder, landed = host.land_batch(team, [member["change_id"] for member in rest], cfg,
                                     zones={member["change_id"]: member["zone"] for member in rest})
    if landed is not None:
        _publish_rest(team, rest, landed, folder, cfg)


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
        host.publish_batch(team, landed, folder, cfg)
    else:
        host.publish_landing(team, landed["change_id"], landed, folder, cfg)
