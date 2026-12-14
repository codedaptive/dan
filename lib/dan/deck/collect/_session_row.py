"""_session_row: one session's row: herdr status, transcript state, metrics, mail, turns and agents."""
from dan.timefmt.epoch import epoch as _epoch

from ._session_sources import _session_sources
from ._worktree_root import _worktree_root
from .turns_left import turns_left


def _role(t2, s):
    data = t2.data
    if s.key == "orc":
        return "orc"
    if s.kind == "lane":
        return "lane"
    if str(data.assistants.get(s.key, {}).get("role", "")).lower() == "designer":
        return "designer"
    return "guard" if s.key == data.manifest.get("guard", "") else "builder" if s.key == data.manifest.get("builder", "") else "assistant"


def _mail_cell(messages, key, now):
    if not messages:
        return None
    by = messages["by_target"].get(key, {})
    oldest = _epoch(by.get("oldest_waiting_ts"))
    oldest_mail = _epoch(by.get("oldest_mail_ts"))
    return {"waiting": by.get("waiting", 0), "held": by.get("held", 0),
            "delivered_today": by.get("delivered_today", 0), "oldest_waiting_s": None if oldest is None else now - oldest,
            "broadcasts": by.get("broadcasts", 0), "oldest_mail_s": None if oldest_mail is None else now - oldest_mail}


def _recent_messages(messages, index, s):
    """The session's five newest recent messages: in when it is the target, else out when it sent them."""
    to, by = index
    out = []
    for i in sorted({*to.get(s.key, ()), *by.get(s.display, ())})[:5]:
        m = messages["recent"][i]
        direction, peer = ("in", m["sender"]) if m["target"] == s.key else ("out", m["recipient"])
        out.append({"ts": m["ts"], "dir": direction, "peer": peer, "kind": m["kind"], "text": m["text"]})
    return out


def _idle_exit(team_ctx, key, status, since, mail, now):
    """Seconds until the loop ends an idle session: only for one herdr shows idle or done, that is not kept awake,
    with no mail waiting for it (ride-along mail is not counted)."""
    if status not in ("idle", "done") or key in team_ctx.keep_awake or not team_ctx.t2.idle_exit_min or since is None \
            or (mail and mail["waiting"]):
        return None
    return max(0.0, team_ctx.t2.idle_exit_min * 60 - (now - since))


def _metric_cells(src, now):
    """Model, effort, context, cache and cost cells from the session's status-line record; the cache's time to
    expiry is counted from now, so it stays exact between reads of the log."""
    m = src["metrics"]
    if not m:
        return {"model": None, "effort": None, "context": None, "cache": None, "cost": None}
    compactions, partial = src["compactions"]
    expires = m["cache_expires_at"]
    return {"model": m["model"], "effort": m["effort"],
            "context": {"used_pct": m["used_pct"], "window": m["window"], "compactions": compactions,
                        "compactions_partial": partial},
            "cache": {"warm": m["cache_warm"], "hit_ratio": m["hit_ratio"],
                      "expires_in_s": None if expires is None else max(0, expires - now)},
            "cost": {"session_usd": m["cost_usd"], "seat_today_usd": src["seat_today_usd"],
                     "seat_today_partial": src["seat_today_partial"]}}


def _turn_cells(info, metrics):
    """Output tokens per turn (a compaction as {"compacted": True}) and the turns-left estimate against the
    status-line record's window."""
    turns = info["turns"] if info else []
    return {"turns": [t if "compacted" in t else t["output"] for t in turns],
            "turns_left": turns_left(turns, metrics["window"] if metrics else None)}


def _session_row(ports, ctx, team_ctx, s, rec, status, since):
    sid = rec.get("sid")
    root = _worktree_root(ports, ctx.cache, str(s.cwd))
    # Refresh transcript state, status-line metrics and subagents every 5 s (the spec's cadence), per session
    # and session id; unchanged tails are cached and a new sid is checked at once. Herdr's status and state.json
    # fields are this refresh's.
    src = ctx.cache.every(("session", team_ctx.t2.product, s.key, sid), ctx.now, 5,
                          lambda: _session_sources(ports, ctx, s, rec, root))
    info = src["info"]
    mail = _mail_cell(team_ctx.messages, s.key, ctx.now)
    return {"team": team_ctx.t2.product, "key": s.key, "name": s.display, "role": _role(team_ctx.t2, s), "agent": s.agent,
            "cwd": str(s.cwd), "worktree": root, "sid": sid, "herdr": {"status": status, "since": since},
            "transcript_state": info["state"] if info else "?", "transcript_mtime": info["mtime"] if info else None,
            **_metric_cells(src, ctx.now), "mail": mail, "draft_since": rec.get("draft_since"),
            "prompt_since": rec.get("prompt_since"), "prompt_first_seen": rec.get("prompt_first_seen"),
            "api_error": rec.get("api_error"),
            "idle_exit_in_s": _idle_exit(team_ctx, s.key, status, since, mail, ctx.now),
            "recent": {"tools": info["tools"] if info else [], "trace": info["trace"] if info else [],
                       "messages": _recent_messages(team_ctx.messages, team_ctx.recent, s)},
            **_turn_cells(info, src["metrics"]),
            # Copies: model.derive writes each agent's flags into its dict, and src is reused by later snapshots.
            "agents": [dict(a) for a in src["agents"]]}
