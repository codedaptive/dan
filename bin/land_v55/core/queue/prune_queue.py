# prune_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def prune_queue(team):
    """Try to remove landed-only entries and set aside entries with missing records or unchecked tips.
    A copy left when land-next renames an entry during landing can otherwise stop queue-run on every pass.
    Try to notify the orchestrator about missing records and send one note for unchecked entries moved aside.
    If an unchecked entry cannot be moved and is the first ready entry (not held, reviewed "land") in queue-run's
    take order (D575), queue-run refuses it on every pass; the queue stops behind it until it is moved, held, or
    corrected."""
    unchecked = []
    for p in entries(team):
        unchecked.extend(prune_entry(team, p))
    if unchecked:
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE",
                        f"Work orders {', '.join(map(str, unchecked))} must each run `land` again because Stage 2 or Stage 3 "
                        f"has no current record for their entries. The entries were moved to {team.dir / 'queue-stale'}.")
        except Exception:
            pass
