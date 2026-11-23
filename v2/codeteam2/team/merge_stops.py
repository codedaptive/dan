STOP_FIELDS = ("stopping_at", "exit_confirmed", "stop_reason")


def _disk_stop_wins(saved: dict, was: dict, rec: dict) -> bool:
    if (saved.get("stopping_at") or 0) > max(was.get("stopping_at") or 0, rec.get("stopping_at") or 0):
        return True
    disk_stop, base_stop, own_stop = (tuple(r.get(field) for field in STOP_FIELDS) for r in (saved, was, rec))
    return disk_stop != base_stop and own_stop == base_stop


def merge_stops(st: dict, base: dict, disk: dict) -> None:
    """Copy each disk stop record (its present STOP_FIELDS) into st, whole, when disk's stop wins; else st's stands.

    Disk's stop wins when (a) its stopping_at is later than both base's and st's, or (b) it differs from base's
    while st's equals base's. (a) keeps a stale snapshot from rolling a stop back; base is needed because a stop the
    caller cleared (the session gone absent) is still on disk from its own last save and would come back. (b) keeps
    another writer's change the caller left alone: a start clears the stop the caller loaded (runtime_start.py),
    and without (b) the caller's save would write that old stop back. No other field is touched; keep_disk_writes
    takes the other disk fields the caller left alone (except a newer start's START_FIELDS, which merge_starts
    copies), and stop records move only here, whole.
    """
    for key, saved in disk.items():
        if not isinstance(saved, dict) or not isinstance(st.get(key, {}), dict):
            continue
        was = base.get(key) if isinstance(base.get(key), dict) else {}
        if _disk_stop_wins(saved, was, st.get(key, {})):
            st.setdefault(key, {}).update({field: saved[field] for field in STOP_FIELDS if field in saved})
