"""_summarise_messages: the messages.db summary from an open database."""
import datetime as dt

from ...store import RUNTIME
from ._epoch import _epoch
from ._local_midnight import _local_midnight
from ._new_target import _new_target


def _top5(counts):
    return [[name, n] for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]


def _count_window(db, now, midnight):
    """Counts over the last day's messages: per hour, today's senders and recipients, broadcasts, deliveries."""
    # Rows from a margin before the window, by local ts text; the exact day and hour tests are made on epochs.
    since = dt.datetime.fromtimestamp(min(midnight, now - 86400) - 3 * 3600).strftime("%Y-%m-%dT%H:%M:%S")
    rows = db.execute("SELECT ts, sender, recipient, target, state, delivered_at FROM messages "
                      "WHERE kind != ? AND (ts >= ? OR delivered_at >= ?)", (RUNTIME, since, since))
    counts = {"hourly": [0] * 24, "senders": {}, "recipients": {}, "broadcasts": 0, "delivered": 0, "by_target": {}}
    for ts, sender, recipient, target, state, delivered_at in rows:
        t = _epoch(ts)
        if t is not None and now - t < 86400:
            counts["hourly"][23 - int(max(now - t, 0) // 3600)] += 1
        if t is not None and t >= midnight:
            counts["senders"][sender] = counts["senders"].get(sender, 0) + 1
            counts["recipients"][recipient] = counts["recipients"].get(recipient, 0) + 1
            counts["broadcasts"] += recipient.lower() == "all"
        if state == "delivered" and (_epoch(delivered_at or ts) or 0) >= midnight:
            counts["delivered"] += 1
            counts["by_target"].setdefault(target, _new_target())["delivered_today"] += 1
    return counts


def _count_waiting(db, by_target):
    """Count non-RUNTIME queued and held messages of any age in by_target and return totals including broadcasts.
    Broadcasts are RULINGs or messages to all (case-insensitive); oldest_mail_ts excludes them."""
    totals = {"queued": 0, "held": 0, "broadcasts_waiting": 0}
    for ts, target, state, kind, recipient in db.execute(
            "SELECT ts, target, state, kind, recipient FROM messages WHERE kind != ? "
            "AND state IN ('queued', 'held') ORDER BY id", (RUNTIME,)):
        entry = by_target.setdefault(target, _new_target())
        entry["waiting"] += 1
        entry["held"] += state == "held"
        entry["oldest_waiting_ts"] = entry["oldest_waiting_ts"] or ts
        broadcast = kind == "RULING" or recipient.lower() == "all"
        entry["broadcasts"] += broadcast
        totals["broadcasts_waiting"] += broadcast
        if not broadcast:
            entry["oldest_mail_ts"] = entry["oldest_mail_ts"] or ts
        totals[state] += 1
    return totals


def _summarise_messages(db, now, counts=None, waiting=None):
    if counts is None:
        counts = _count_window(db, now, _local_midnight(now))
        waiting = _count_waiting(db, counts["by_target"])
    # The newest 200 serve each session's "recent messages"; the snapshot's own list keeps the newest 10.
    recent = [{"id": i, "ts": ts, "sender": sender, "kind": kind, "recipient": recipient, "target": target,
               "text": " ".join(body.split())[:80]}
              for i, ts, sender, kind, recipient, target, body in db.execute(
                  "SELECT id, ts, sender, kind, recipient, target, substr(body, 1, 400) FROM messages "
                  "WHERE kind != ? ORDER BY id DESC LIMIT 200", (RUNTIME,))]
    return {"hourly": counts["hourly"], "last_hour": counts["hourly"][23], "top_senders": _top5(counts["senders"]),
            "top_recipients": _top5(counts["recipients"]), "broadcasts_today": counts["broadcasts"], **waiting,
            "delivered_today": counts["delivered"],
            "last": [{k: r[k] for k in ("id", "ts", "sender", "kind", "recipient", "target", "text")}
                     for r in recent[:10]],
            "recent": recent, "by_target": counts["by_target"],
            "max_id": db.execute("SELECT COALESCE(MAX(id), 0) FROM messages").fetchone()[0]}
