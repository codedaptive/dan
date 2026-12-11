from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerecord_approval(team: Team, change: str, change_id: str, zone: str, current: str, previous: str | None) -> None:
    """Move the approval of the zone's squash out to its current commit when kept_approval keeps it: the diff unchanged
    since (settled S-3), or only Kong's recorded fix since the commit the approval names; exit 3 otherwise. The keep
    runs forward only: when current was made before the approval (made_after_approval False), or their order cannot
    be shown (None), it exits 3 before kept_approval is asked and saves nothing. The save runs under the approvals
    lock, after reading the approval at previous again there: one already moved to current since the first read (a
    zone move re-recorded it) prints unchanged and saves nothing; one a send-back dropped (it names neither previous
    nor current) is refused with exit 3 and nothing is saved (SPEC v5.5 §9). A move saved tells the integration
    builder (ready_to_builder) when it lands (landing_when); an approval already at current tells no one. change and change_id only name the
    squash in the printed lines and the builder's READY."""
    if previous is None:
        host.die(f"approve {change}: no approval recorded; review it and approve {change} <commit>")
    if previous == current:
        print(f"approved {change_id} {current} (unchanged)")
        return
    verdict = host.made_after_approval(team, host.approval_record(team, zone, previous) or {}, current)
    if verdict is False:
        host.die(f"approve {change}: {current} is older than its approval at {previous}; review it and approve "
            f"{change} {current}", host.GATE)
    if verdict is None:
        host.die(f"approve {change}: the order of {current} and its approval at {previous} cannot be shown (a time "
            f"is unreadable); review it and approve {change} {current}", host.GATE)
    kept = host.kept_approval(team, zone, previous, current)
    if kept is None:
        host.die(f"approve {change}: changed since its approval at {previous}; review show --since-approval, then "
            f"approve {change} {current}", host.GATE)
    with host.approvals_lock(team):
        recorded = (host.approval_record(team, zone, previous) or {}).get("commit_id")
        if recorded == current:
            print(f"approved {change_id} {current} (unchanged)")
            return
        if recorded != previous:
            host.die(f"approve {change}: its approval at {previous} was dropped; Kong reviews it again", host.GATE)
        host.save_kept_approval(team, zone, change_id, current, kept, previous)
    host.ready_to_builder(team, zone, change_id, current, host.landing_when(team, zone, current))
