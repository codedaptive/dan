from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def batch_queue(team: Team) -> dict[str, str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6), as {change_id: its zone} in landing order: each zone's
    squash out (zone_squash) that has an approval
    (approval_record of the zone, at the squash's commit, zone_squash_commit, for an old-form record), ordered by the
    time of that approval ("approved"), ties by change ID. The approval counts only at its own commit or forward of
    it: a squash back at a commit made before the approval (made_after_approval false) does not queue. A zone whose squash does not resolve to one commit (a
    divergent squash) does not queue, nor does one whose squash's change ID is held (squash_holds, land-hold CHANGE),
    which counts as unapproved. An approved zone a landing set holds (zone_set, §17) refuses the whole queue
    (exit 2). The zones go with the queue: land_batch takes each member's zone from it."""
    approved = {}
    holds = host.squash_holds(team)
    for zone in host.v55_zones(team):
        change_id = host.zone_squash(team, zone)
        commit = None if change_id is None or change_id in holds else host.zone_squash_commit(team, zone)
        record = None if commit is None else host.approval_record(team, zone, commit)
        if record is not None and (record["commit_id"] == commit or host.made_after_approval(team, record, commit)):
            # save_approval writes the time with its UTC offset, so approvals recorded under different offsets still
            # order by time.
            approved[zone] = (host.dt.datetime.fromisoformat(record["approved"]), change_id)
    for zone in approved:
        host.zone_set(team, zone)
    return {approved[zone][1]: zone for zone in sorted(approved, key=approved.__getitem__)}
