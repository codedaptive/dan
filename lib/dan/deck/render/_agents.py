"""The agents list: a header, then one row per agent on a shared time axis."""
from dan.timefmt.duration import duration, timer

from ._c import _c
from ._cut import _cut
from ._dicts import _dicts
from ._len import _len
from ._num import _num
from ._pad import _pad
from ._tag import _tag


def _count(x):
    return "?" if _num(x) is None else (f"{x / 1000:.1f}k" if x >= 1000 else f"{x:.0f}")


def _lane(a, t0, now, cells, colour, tag):
    start, last = _num(a.get("started")), _num(a.get("last_write"))
    if start is None or last is None:
        return _c("?", "amber")
    span = max(1, now - t0)
    x0 = max(0, min(cells - 1, int((start - t0) / span * cells)))
    x1 = max(x0 + 1, min(cells, int((last - t0) / span * cells) + 1))
    return _c("·" * x0, "faint") + _tag(_c("━" * (x1 - x0), colour), tag) + _c("·" * (cells - x1), "faint")


def _agent_badges(a, now):
    flags = a.get("flags") or {}
    row = []
    if successor := flags.get("superseded_by"):
        row += _c(f" abandoned, superseded by {successor} ", "dim")
    if flags.get("stalled"):
        last = _num(a.get("last_write"))
        row += _c(f" stalled {duration(now - last) if last is not None else '?'} ", "salmon")
    if flags.get("waiting_on_finished_child"):
        row += _c(" waits on finished child ", "salmon")
    if flags.get("orphan"):
        row += _c(" orphan ", "amber")
    if zone := flags.get("waiting_on_lock"):
        row += _c(f" waiting on {zone} ", "amber")
    return row


def _agent_tail(s, a, now, all_agents):
    start, last = _num(a.get("started")), _num(a.get("last_write"))
    end = last if a.get("finished") else now
    elapsed = timer(end - start) if end is not None and start is not None else "?"
    tail = _c(f" {elapsed:>5}", "dim") + _agent_badges(a, now)
    return tail + (_c(f" {s.get('name') or '?'}", "dim") if all_agents else [])


def _agent_row(a, i, t0, now, label_width, lane_width, tail, motion):
    flags = a.get("flags") or {}
    glyph, colour = (("✓", "green") if a.get("finished") else
                     ("○", "dim") if flags.get("superseded_by") else
                     ("■", "salmon") if flags.get("stalled") else ("●", "blue"))
    indent = "  " * max(0, int(_num(a.get("depth")) or 1) - 1)
    label = _pad(_c(f"{indent}{i}: {a.get('description') or a.get('type') or '?'}"), label_width)
    flow = "~flow" if motion and glyph == "●" else None
    return _c(glyph + " ", colour) + label + _c(" ") + _lane(a, t0, now, lane_width, colour, flow) + tail


def _agent_detail(a, now, width):
    last = _num(a.get("last_write"))
    detail = _c(f"  {a.get('type') or '?'} · {_count(a.get('tokens'))} tokens · last write "
                f"{duration(now - last) if last is not None else '?'} ago", "dim")
    if holder := (a.get("flags") or {}).get("lock_holder"):
        held = _c(f" · held by {holder['pid']}", "dim")
        detail = _cut(detail, width - _len(held) - 1) + held + _c(f" {holder['command']}", "dim")
        return _cut(detail, width)
    return detail


def _agents(vis, now, cursor, all_agents, width, expanded, motion):
    chosen = vis if all_agents else vis[cursor:cursor + 1]
    pairs = sorted([(s, a) for _, _, s in chosen for a in _dicts(s.get("agents"))], key=lambda p: _num(p[1].get("started")) or 0)
    if not pairs:
        return []
    running = sum(not a.get("finished") for _, a in pairs)
    head = (_c("agents", "bold") + _c(" · ", "dim") + _c(f"{running} running", "green bold")
            + _c(f" · {len(pairs)} total", "bold") + (_c(" · all sessions", "dim") if all_agents else []))
    rows = [_pad(head, width - 9) + _c(" ⏎ expand", "faint")]
    t0 = min((_num(a.get("started")) for _, a in pairs if _num(a.get("started")) is not None), default=now)
    tails = [_agent_tail(s, a, now, all_agents) for s, a in pairs]
    widest = max(_len(tail) for tail in tails)
    label_width = max(10, min(22, width - widest - 19))
    lane_width = max(8, min(16, width - label_width - widest - 3))
    for i, ((_, a), tail) in enumerate(zip(pairs, tails), 1):
        rows.append(_agent_row(a, i, t0, now, label_width, lane_width, tail, motion))
        if expanded:
            rows.append(_agent_detail(a, now, width))
    return rows
