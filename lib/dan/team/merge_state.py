"""Field ownership and timestamp ordering for concurrent state writers."""


def start_is_newer(saved: dict, rec: dict) -> bool:
    """Shared so keep_disk_writes' skip uses exactly merge_starts' test, or a newer start is split again."""
    return (saved.get("starting_at") or 0) > (rec.get("starting_at") or 0)


START_FIELDS = ("sid", "start_id", "delivery_id", "earlier_sids", "starting_at", "awaiting_turn", "alerted",
                "wake_requested", "first_turn_seen", "recovery_pending", "last_mid", "last_mids", "startup_mids",
                "agents_checked", "agents_resumed", "agents_resume", "agents_missing", "agents_resumes",
                "address", "started_at", "previous_address", "reason", "parent", "ended_at", "exit_code", "end_reason",
                "deliveries", "delivered_count", "redelivered_count", "slash_sent", "launch_draft",
                "launch_backlog", "recovery_failed")


def _take_start(rec: dict, saved: dict) -> None:
    if saved.get("start_id") and saved["start_id"] != rec.get("start_id"):
        rec.pop("recovery_failed", None)
    rec.update({field: saved[field] for field in START_FIELDS if field in saved})


def merge_starts(st: dict, disk: dict) -> list[str]:
    """Copy present START_FIELDS from newer disk starts and later disk wakes into st; return changed keys.

    A newer disk start's present START_FIELDS are copied together, wake_requested among them. Within one
    start, a disk wake is copied only if later than both the record's wake and its start.
    """
    merged = []
    for key, saved in disk.items():
        if not isinstance(saved, dict) or not isinstance(st.get(key, {}), dict):
            continue
        rec = st.get(key, {})
        changed = False
        if start_is_newer(saved, rec):
            rec = st.setdefault(key, {})
            _take_start(rec, saved)
            changed = True
        wake = saved.get("wake_requested") or 0
        if wake > max(rec.get("wake_requested") or 0, rec.get("starting_at") or 0):
            st.setdefault(key, {})["wake_requested"] = wake
            changed = True
        if changed:
            merged.append(key)
    return merged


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


_MISSING = object()


def keep_disk_writes(st: dict, base: dict, disk: dict) -> None:
    """Copy into st each disk field another writer changed since base was loaded and st left as base had it.

    A field st changed keeps st's value; a field absent on disk is never deleted from st. STOP_FIELDS are never
    copied: a stop record moves whole, through merge_stops. START_FIELDS are not copied from a disk start newer than
    st's: merge_starts copies that start's present START_FIELDS together; otherwise they follow the rule above."""
    for key, saved in disk.items():
        rec = st.get(key, {})
        if not isinstance(saved, dict) or not isinstance(rec, dict):
            continue
        was = base.get(key) if isinstance(base.get(key), dict) else {}
        skip = STOP_FIELDS + START_FIELDS if start_is_newer(saved, rec) else STOP_FIELDS
        fields = {field: value for field, value in saved.items()
                  if field not in skip and was.get(field, _MISSING) != value
                  and rec.get(field, _MISSING) == was.get(field, _MISSING)}
        if fields:
            st.setdefault(key, {}).update(fields)
