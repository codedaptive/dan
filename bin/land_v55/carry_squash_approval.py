from __future__ import annotations

host: object


def carry_squash_approval(team: Team, zone: str, made, approved: str | None) -> None:
    """Carry the zone's approval at approved, read before a rework, to the reworked squash made (SPEC v5.5 §7 step 4):
    when made was made after the approval and kept_approval keeps it, re-record it under the approvals lock, if the
    approval still names approved there, and send the builder READY; no message goes to Kong. Otherwise print why it
    was not carried. No approval held prints nothing."""
    if approved is None:
        return
    current = made.commit_id
    if not host.made_after_approval(team, host.approval_record(team, zone, approved) or {}, current):
        print(f"approval not carried: {current} is not shown made after its approval at {approved}; review it")
        return
    kept = host.kept_approval(team, zone, approved, current)
    if kept is None:
        print(f"approval not carried: {made.change_id} changed since its approval at {approved}; review it")
        return
    with host.approvals_lock(team):
        if host.approved_commit(team, zone, approved) != approved:
            print(f"approval not carried: its approval at {approved} was dropped; review it")
            return
        host.save_kept_approval(team, zone, made.change_id, current, kept, approved)
    print(f"approval carried: {made.change_id} {current} keeps its approval at {approved}")
    host.ready_to_builder(team, zone, made.change_id, current, host.landing_when(team, zone, current))
