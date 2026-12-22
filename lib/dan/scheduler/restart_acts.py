from collections.abc import Sequence, Set

from .restart_marked import restart_marked


def restart_acts(keys: Sequence[str], status: dict[str, str], st: dict[str, dict], now: float,
                 turn_ends: set[str], held: Set[str] = frozenset(), acts: Sequence[tuple] = ()) -> list[tuple]:
    for key in keys:
        rec = st.get(key, {})
        if rec.get("restart_pending") and rec.get("restart_marked_at") is None:
            rec["restart_marked_at"] = now

    restarts = restart_marked(keys, status, st, now, turn_ends, held=held, acts=acts)
    return _merge(acts, restarts)


def _merge(acts: Sequence[tuple], restarts: list[tuple]) -> list[tuple]:
    dropped: dict[str, list[int]] = {act[1]: [] for act in restarts}
    kept = []
    for act in acts:
        if act[0] not in ("deliver", "start") or act[1] not in dropped:
            kept.append(act)
        elif act[0] == "deliver":
            mids = act[2]
            dropped[act[1]].extend((mids,) if isinstance(mids, int) else mids)
    for act in restarts:
        key = act[1]
        kept.append(("restart", key, act[2] if len(act) > 2 else "sleep", tuple(dropped[key])))
    return kept
