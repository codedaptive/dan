# advance_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def advance_queue(team: Team) -> bool:
    """One step of queue-run, its identity retained for the runner's restart notice. The queue is taken in priority
    order (queue_priorities: land-next's entries first, then each class), then queue order, a stable sort (D575). A
    ready owed entry whose members' branches moved past their queued tips is held first (lane_hold_moved_owed), so it is
    not taken and the rest of its batch lands. The first ready entry queued without the owed integration step lands
    alone under Lock (ready_batch). Otherwise every ready entry that owes it goes to queue_batch as one batch, in that
    order: its integration step once, then Stage 4. On a failure, the entries whose diff holds code on the failure's
    path, from the run's record, go back to their zones and the rest land (rule 13, D554).
    queue_batch runs after Lock is released, since its tests run for a long time and it takes Lock itself to land.
    Before it takes Lock, a pass under [land] v55 with no restart pending and integration and base on their recorded
    positions (retry_gates_open, which only reads) retries the zones a publish put off, left conflicted, saw ccwuji
    refuse or failed to move (§9.3), so it does not wait on another process's landing: each listed zone that has a
    folder or a zone/<zone> branch is tried onto base again (one put off, conflicted, refused or failed again stays
    listed; one already at base, not published, marked or held, leaves the record untried), except a refused one
    whose refused_key is unchanged, which stays listed untried (while the published zone is such a one, so do the
    zones it would be moved with; those the record marks published still move alone), and a zone with neither that
    holds a failure or a conflicted or refused move stays listed, unmoved, until one returns or a publish's zones
    omit it (a put-off one with neither leaves the record). Under Lock it lands nothing while a restart is pending
    or, under [land] v55, while integration or base is off its recorded position (positions_hold). A publish made
    under Lock moves its zones once Lock is released, in this process before this call goes on or returns
    (moves_after_lock): another process can land meanwhile, but this process's next pass starts after the moves."""
    prune_queue(team)
    if retry_gates_open(team):
        retry_zone_moves(team)
    with moves_after_lock(team), Lock(team):
        if (team.dir / "restart" / "queue-run.json").exists():
            return False
        if positions_hold(team):
            return False
        queued = {p: json.loads(p.read_text()) for p in entries(team)}
        lane_hold_moved_owed(queued, entry_current, lambda p, e: lane_hold_moved(team, p, e, entry_members(e),
                                                                                 zone_session, lane_branch_head))
        priorities = queue_priorities(team, queued)
        alone, batch = ready_batch(sorted(queued.items(), key=lambda item: priorities[item[0]]))
        if alone is not None:
            # land_entry consumes the queue file, so retain its contents until the boundary check.
            team._restart_job = (time.time(), lambda: f"Stage 4 landing of {queued[alone]['wo']}")
            return land_entry(team, alone) != REFUSED
        if not batch:
            return False
        team._restart_job = (time.time(), lambda: "Stage 2 integration step and Stage 4 landing of "
                                                  + ", ".join(queued[p]["wo"] for p in batch))
    # The module itself, as a namespace queue_batch reads the team-bound functions from at call time.
    return queue_batch(team, batch, SimpleNamespace(**globals()))
