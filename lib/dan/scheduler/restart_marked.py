"""The sessions marked for a restart that can be ended for it this tick."""
from collections.abc import Sequence, Set

from dan.model.scheduler import READY

from .constants import STOP_GRACE_S

_RESTART_DEADLINE_S = 3600


def restart_marked(keys: Sequence[str], status: dict[str, str], st: dict[str, dict], now: float,
                   turn_ends: set[str], held: Set[str] = frozenset(), acts: Sequence[tuple] = ()) -> list[tuple]:
    """End marked sessions when safe, or at a turn end after an hour even if busy."""
    stopping = {a[1] for a in acts if a[0] == "stop"}
    restarts = []
    for k in keys:
        rec = st.get(k, {})
        if not rec.get("restart_pending") or k in held or k in stopping:
            continue
        if status.get(k) in READY and not _held_by_record(rec, now):
            restarts.append(("restart", k))
        elif k in turn_ends and status.get(k) != "absent" and _due(rec, now):
            restarts.append(("restart", k, "asked"))
    return restarts


def _due(rec, now):
    stamp = rec.get("restart_marked_at")
    return (type(stamp) in (int, float) and now - stamp >= _RESTART_DEADLINE_S
            and not _leaving(rec, now))


def _leaving(rec, now):
    return now - (rec.get("stopping_at") or 0) < STOP_GRACE_S


def _held_by_record(rec, now):
    """Its own record holds it: a turn awaited, a view or a draft, background work, or a recent /exit."""
    return bool(rec.get("awaiting_turn") or rec.get("view") or rec.get("draft_since")
                or (rec.get("bg_until") or 0) > now or _leaving(rec, now))
