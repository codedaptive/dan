"""_metrics_state: a status-line log followed across reads, its newest record per session."""
from dan.timefmt.epoch import epoch as _epoch

from ._read_new import _read_new


def _metrics_fields(rec):
    raw = rec.get("raw") or {}
    window, cost, cache = raw.get("context_window") or {}, raw.get("cost") or {}, raw.get("prompt_cache") or {}
    return {"used_pct": window.get("used_percentage"), "window": window.get("context_window_size"),
            "cost_usd": cost.get("total_cost_usd"), "cache_warm": cache.get("warm"),
            "cache_expires_at": cache.get("expires_at"), "hit_ratio": cache.get("hit_ratio"),
            "model": (raw.get("model") or {}).get("id"), "effort": (raw.get("effort") or {}).get("level"),
            "ts": _epoch(rec.get("ts")), "cwd": raw.get("cwd") or rec.get("cwd"),
            "transcript_path": raw.get("transcript_path")}


def _metrics_state(ports, path, cache):
    """The status-line log followed to its end: the last record of every session id seen so far."""
    state = cache.follow.setdefault(("metrics", str(path)), {})
    for rec in _read_new(ports, state, path):
        sid = rec.get("session_id") or (rec.get("raw") or {}).get("session_id")
        if sid:
            state.setdefault("last", {})[sid] = _metrics_fields(rec)
    return state
