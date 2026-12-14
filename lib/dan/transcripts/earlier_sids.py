"""earlier_sids: a seat's earlier session ids, kept when its sid is replaced."""

# The newest this many earlier sessions are kept, so a seat's record stays small across many starts and clears.
EARLIER_SIDS_MAX = 20


def earlier_sids(rec: dict, sid: str | None, ended_at: float, disk: dict | None = None) -> list[dict]:
    """A new list of rec's earlier sids, newest last, the newest EARLIER_SIDS_MAX kept; rec and disk are not changed.

    rec's entries come first and keep their end times. With disk (the same seat's record on disk, which a caller's rec
    may be behind or ahead of), disk's entries rec lacks are added and the list ordered by end time. Then disk's sid
    and rec's sid, each when set, not sid and not yet listed, are added ended at ended_at."""
    kept = list(rec.get("earlier_sids") or [])
    if disk is not None:
        known = {e.get("sid") for e in kept}
        kept = sorted(kept + [e for e in disk.get("earlier_sids") or [] if e.get("sid") not in known],
                      key=lambda e: e.get("ended_at") or 0)
    for old in ((disk or {}).get("sid"), rec.get("sid")):
        if old and old != sid and old not in {e.get("sid") for e in kept}:
            kept.append({"sid": old, "ended_at": ended_at})
    return kept[-EARLIER_SIDS_MAX:]
