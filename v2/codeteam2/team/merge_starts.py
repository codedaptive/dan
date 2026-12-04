from .start_is_newer import start_is_newer

START_FIELDS = ("sid", "earlier_sids", "starting_at", "awaiting_turn", "alerted", "wake_requested",
                "first_turn_seen", "last_mid", "last_mids", "startup_mids", "start_completion", "start_term",
                "agents_checked", "agents_resumed", "agents_resume", "agents_missing", "agents_resumes")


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
            rec.update({field: saved[field] for field in START_FIELDS if field in saved})
            changed = True
        wake = saved.get("wake_requested") or 0
        if wake > max(rec.get("wake_requested") or 0, rec.get("starting_at") or 0):
            st.setdefault(key, {})["wake_requested"] = wake
            changed = True
        if changed:
            merged.append(key)
    return merged
