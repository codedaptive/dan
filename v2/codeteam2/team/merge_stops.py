STOP_FIELDS = ("stopping_at", "exit_confirmed", "stop_reason")


def merge_stops(st: dict, base: dict, disk: dict) -> None:
    """Copy the present STOP_FIELDS of each disk stop later than both base's and st's stop into st.

    Only a stop recorded on disk after the caller loaded base, and later than any stop the caller made itself, is
    taken; a stale snapshot never rolls a stop back, and no other field is touched. base is needed because a stop
    the caller cleared (the session gone absent) is still on disk from its own last save and would come back.
    keep_disk_writes takes disk fields the caller left alone; this takes a later disk stop over the caller's own.
    """
    for key, saved in disk.items():
        if not isinstance(saved, dict) or not isinstance(st.get(key, {}), dict):
            continue
        was = base.get(key) if isinstance(base.get(key), dict) else {}
        stop = saved.get("stopping_at") or 0
        if stop > max(was.get("stopping_at") or 0, st.get(key, {}).get("stopping_at") or 0):
            st.setdefault(key, {}).update({field: saved[field] for field in STOP_FIELDS if field in saved})
