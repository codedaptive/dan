from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def add_to_landed(team: Team, what: str, change: str | None, rec: dict) -> None:
    """land-change while the landing `rec` waits in LANDING_FILE (SPEC v5.5 §8, "Adding to a landed batch"). The
    batch form (`change` None) adds every squash batch_queue holds that is not one of rec's members, in its order
    (approval order, a set whole and in set order), while rec has no "g7_started" (its G7 not started) and no
    "no_build" (published without G7). land_batch lands them after rec's members, which are never merged again; a set
    member that is skipped or conflicts puts integration back on rec's position. Any added: the record keeps rec's
    members and fields, with the added members after them and "added" its time, and waits for one verdict over the
    whole batch (wait_for_verdict). None added: rec and integration stay as they were, exit 2 when any conflicted,
    else 3. A named change, or nothing to add, is refused, exit 5, naming each change that waits."""
    if change is None and "g7_started" not in rec and "no_build" not in rec:
        landed = {member["change_id"] for member in host.landing_members(rec)}
        with host.jj_failures(what):
            queue = host.batch_queue(team)
        added = {change_id: queue[change_id] for change_id in queue if change_id not in landed}
        if added:
            _add(team, rec, added)
            return
    ids = [member["change_id"] for member in host.landing_members(rec)]
    if len(ids) == 1:
        host.die(f"{what}: {ids[0]} is landed and waits for its verdict: land-verdict {ids[0]} pass|fail")
    host.die(f"{what}: {' '.join(ids)} are landed and wait for one verdict: land-verdict pass|fail")


def _add(team: Team, rec: dict, queue: dict[str, str]) -> None:
    """Land queue ({change_id: zone}) after rec's members and leave the whole batch waiting, or exit 2 or 3."""
    conflicted = []
    with host.jj_failures("land-change"):
        folder, added = host.land_batch(team, list(queue), conflicted, queue, landed=rec)
    if added is None:
        host.sys.exit(host.CONFLICT if conflicted else host.GATE)
    host.wait_for_verdict(team, None, added, folder, "land-change")
