"""The deck's screen, drawn from one snapshot dict (what collect returns) and nothing else.

render() turns a snapshot into rows of (text, colour) segments; draw() puts rows on a curses screen. Tests call
render() with a fixture snapshot, so no terminal is needed. A source that failed shows `?`; a missing key never
raises. Narrow widths drop columns (lowest priority first), never rows.
"""
import datetime as dt

COLOURS = ("red", "green", "yellow", "cyan", "dim", "bold", None)
SPARK = " ▁▂▃▄▅▆▇█"
GAP = "  "
# The fleet panel's red lines, equal to model's default heartbeat_red_s and disk_red_gb. render reads only the
# snapshot and imports nothing from model, so a --threshold override changes the alerts, not these colours.
HEARTBEAT_RED_S = 60
DISK_RED_GB = 50
# Alert lines shown when the screen height is known, so the alerts strip cannot push the sessions off a short screen.
ALERT_ROWS = 6
# The worktree folders the disk panel lists: collect's DISK_PARTS (model.BUILD_PARTS is the build-output subset).
BUILD_PARTS = ("cargo-target", "target", ".build", "node_modules", ".codegraph", "scratchpad")
# Alert kinds drawn red; over_cap and build_output are warnings and draw yellow.
RED_KINDS = ("blocked", "held", "heartbeat", "stalled", "child_finished", "disk_low")
# Characters in a subagent's bar on the shared time axis.
LANE_WIDTH = 12


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _c(text, colour=None):
    return [(str(text), colour)]


def _unknown():
    return _c("?", "yellow")


def _dur(s):
    s = _num(s)
    if s is None:
        return "?"
    s = max(int(s), 0)
    if s < 60:
        return f"{s}s"
    if s < 3600:
        return f"{s // 60}m"
    if s < 86400:
        return f"{s // 3600}h{s % 3600 // 60:02d}m"
    return f"{s // 86400}d{s % 86400 // 3600}h"


def _gb(x):
    x = _num(x)
    return "?" if x is None else (f"{x:.0f}G" if x >= 100 else f"{x:.1f}G")


def _count(x):
    x = _num(x)
    return "?" if x is None else (f"{x / 1000:.1f}k" if x >= 1000 else f"{x:.0f}")


def _clock(ts):
    """HH:MM local, from an epoch number or an ISO string; `?` otherwise."""
    try:
        when = dt.datetime.fromtimestamp(ts) if _num(ts) is not None else dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"
    return when.astimezone().strftime("%H:%M")


def sparkline(counts):
    """One character per count, scaled to the largest; a zero is a space."""
    nums = [_num(n) or 0 for n in counts]
    top = max(nums, default=0)
    return "".join(" " if n <= 0 else SPARK[1 + int(n / top * 7)] for n in nums)


def _len(row):
    return sum(len(text) for text, _ in row)


def _clip(row, width):
    out, left = [], width
    for text, colour in row:
        if left <= 0:
            break
        out.append((text[:left], colour))
        left -= len(text)
    return out


def _shorten(row, width):
    """A cell cut to `width`, with an ellipsis when something was lost."""
    if _len(row) <= width:
        return row
    return _clip(row, width - 1) + [("…", None)]


def _table(cols, rows, width, header=True):
    """Rows of cells (each a list of segments) laid out in aligned columns. cols is [(title, priority, max_width)];
    while the table is wider than `width`, the column with the highest priority number (rightmost on a tie)
    is dropped. Priority 0 is never dropped. Every row is clipped to `width`."""
    cells = [[_shorten(cell, cols[i][2]) for i, cell in enumerate(row)] for row in rows]
    wid = [max([len(title) if header else 0] + [_len(row[i]) for row in cells]) for i, (title, _, _) in enumerate(cols)]
    kept = list(range(len(cols)))

    def total():
        return sum(wid[i] for i in kept) + len(GAP) * (len(kept) - 1)

    while total() > width:
        droppable = [i for i in kept if cols[i][1] > 0]
        if not droppable:
            break
        kept.remove(max(droppable, key=lambda i: (cols[i][1], i)))

    def line(parts):
        out = []
        for n, i in enumerate(kept):
            part = parts[i]
            out += part
            if n < len(kept) - 1:
                out.append((" " * (wid[i] - _len(part)) + GAP, None))
        return _clip(out, width)

    out = [line([_c(title, "dim") for title, _, _ in cols])] if header else []
    return out + [line(row) for row in cells]


def _teams(snap, team_filter):
    return [t for t in snap.get("teams") or [] if team_filter in (None, t.get("name"))]


def visible(snap, team_filter=None):
    """(id, team, session) for every session on screen, in order; id is "team/key". The cursor indexes this."""
    return [(f"{t.get('name')}/{s.get('key')}", t, s) for t in _teams(snap, team_filter) for s in t.get("sessions") or []]


def _title(snap, now, team_filter):
    took = _num(snap.get("took_s"))
    row = _c("codeteam deck", "bold") + _c(f"  {_clock(now) if now else '?'}")
    row += _c(f"  refresh {took:.1f}s" if took is not None else "  refresh ?")
    if team_filter:
        row += _c(f"  team {team_filter}", "cyan")
    if snap.get("errors"):
        row += _c(f"  {len(snap['errors'])} source errors", "red")
    return [row + _c("  [j/k move] [enter expand] [a agents] [t team] [d disk] [q quit]", "dim")]


def _team_state(t):
    state = t.get("state") or "?"
    colour = {"up": "green", "down": "red", "HALTED": "red", "v1": "dim"}.get(state, "yellow")
    return _c(state, colour)


def _fleet(teams, snap, width):
    cols = [("team", 0, 20), ("state", 1, 8), ("loop", 2, 8), ("running", 3, 18), ("mail", 4, 8), ("msgs/h", 5, 8),
            ("free", 6, 8)]
    rows = []
    for t in teams:
        beat = _num(t.get("heartbeat_age_s"))
        free = t.get("free_gb")
        free = _num(free) if _num(free) is not None else _num((snap.get("volume") or {}).get("free_gb"))
        lanes, cap = t.get("lanes_running"), t.get("cap")
        over = _num(lanes) is not None and _num(cap) is not None and lanes > cap
        rows.append([
            _c(t.get("name") or "?"), _team_state(t),
            _c(_dur(beat), "red" if beat is not None and beat > HEARTBEAT_RED_S else None) if beat is not None
            else _unknown(),
            _c(f"{_count(t.get('running'))} run, lanes {_count(lanes)}/{_count(cap)}", "yellow" if over else None),
            _c(_count(t.get("mail_waiting")), None) if _num(t.get("mail_waiting")) is not None else _unknown(),
            _c(_count(t.get("msgs_last_hour"))) if _num(t.get("msgs_last_hour")) is not None else _unknown(),
            _c(_gb(free), "red" if free is not None and free < DISK_RED_GB else None) if free is not None
            else _unknown()])
    return [_c("FLEET", "bold")] + _table(cols, rows, width)


def _model(s):
    model = str(s.get("model") or "?").removeprefix("claude-")
    return _c(f"{model}/{s.get('effort') or '?'}", "dim")


def _state_cell(s, now):
    herdr, flags = s.get("herdr") or {}, s.get("flags") or {}
    status = herdr.get("status") or "?"
    since = _num(herdr.get("since"))
    age = _dur(now - since) if since is not None else "?"
    if status == "blocked":
        return _c(f"blocked {_dur(flags.get('blocked_for_s')) if flags.get('blocked_for_s') is not None else age}",
                  "red")
    if status == "?":
        return _unknown()
    if status == "absent":
        return _c(f"ended {age}", "dim")
    if flags.get("between_turns"):
        return _c(f"between turns {age}", "yellow")
    return _c(f"{status} {age}", "green" if status == "working" else None)


def _context_cell(s):
    ctx = s.get("context")
    pct = _num((ctx or {}).get("used_pct"))
    if pct is None:
        return _unknown()
    filled = max(0, min(5, round(pct / 20)))
    comp = _count(ctx.get("compactions")) + ("+" if ctx.get("compactions_partial") else "")
    return _c(f"[{'#' * filled}{'-' * (5 - filled)}] {pct:.0f}% c{comp}", "red" if pct >= 90 else None)


def _cache_cell(s):
    cache = s.get("cache")
    warm = (cache or {}).get("warm")
    if warm is None:
        return _unknown()
    if not warm:
        return _c("cold", "dim")
    hit = _num(cache.get("hit_ratio"))
    return _c(f"warm {_dur(cache.get('expires_in_s'))} {'?' if hit is None else f'{hit * 100:.0f}%'}")


def _cost_cell(s):
    cost = s.get("cost")
    now_usd, seat = _num((cost or {}).get("session_usd")), _num((cost or {}).get("seat_today_usd"))
    if now_usd is None:
        return _unknown()
    seat_text = "?" if seat is None else f"${seat:.2f}" + ("+" if cost.get("seat_today_partial") else "")
    return _c(f"${now_usd:.2f}/{seat_text}")


def _mail_cell(s):
    mail = s.get("mail")
    if not isinstance(mail, dict):
        return _c("held", "red") if (s.get("flags") or {}).get("held") else _unknown()
    oldest = mail.get("oldest_waiting_s")
    cell = _c(f"w{_count(mail.get('waiting'))} d{_count(mail.get('delivered_today'))} "
              f"o{'-' if oldest is None else _dur(oldest)}")
    held = _num(mail.get("held"))
    return cell + (_c(f" held {held:.0f}", "red") if held else [])


def _flags_cell(s):
    flags = s.get("flags") or {}
    parts = []
    if flags.get("waiting_on_finished_child"):
        parts.append(_c("child done", "red"))
    if s.get("draft_since") is not None or flags.get("typing"):
        parts.append(_c("typing", "yellow"))
    if s.get("api_error") or flags.get("api_error"):
        parts.append(_c("api error", "yellow"))
    if _num(s.get("idle_exit_in_s")) is not None:
        parts.append(_c(f"exit {_dur(s['idle_exit_in_s'])}", "dim"))
    return [seg for i, part in enumerate(parts) for seg in (part if i == 0 else _c(" ") + part)]


def _detail(s):
    """The expanded session's last tool calls and last messages in and out, one row each."""
    recent = s.get("recent") or {}
    rows = [_c(f"      tool  {t.get('name') or '?'}  {t.get('summary') or ''}", "dim") for t in recent.get("tools") or []]
    for m in recent.get("messages") or []:
        arrow = "<-" if m.get("dir") == "in" else "->"
        rows.append(_c(f"      msg {arrow} {_clock(m.get('ts'))}  {m.get('peer') or '?'}  {m.get('kind') or ''}  "
                       f"{m.get('text') or ''}", "dim"))
    return rows or [_c("      nothing recent", "dim")]


def _sessions(vis, now, cursor, expanded, width):
    """The sessions table, grouped by team, with expanded sessions' detail rows. Returns (rows, cursor_row)."""
    cols = [("", 0, 1), ("session", 0, 20), ("role", 2, 8), ("model", 8, 16), ("state", 1, 20), ("context", 4, 16),
            ("cache", 7, 14), ("cost", 6, 16), ("mail", 3, 24), ("flags", 5, 30)]
    cells = [[_c(">", "bold") if n == cursor else _c(" "), _c(s.get("name") or s.get("key") or "?", "bold" if n == cursor else None),
              _c(s.get("role") or "?"), _model(s), _state_cell(s, now), _context_cell(s), _cache_cell(s), _cost_cell(s),
              _mail_cell(s), _flags_cell(s)] for n, (_, _, s) in enumerate(vis)]
    table = _table(cols, cells, width)
    rows, cursor_row, team = [_c("SESSIONS", "bold"), table[0]], 0, object()
    for n, (sid, t, s) in enumerate(vis):
        if t is not team:
            team = t
            rows.append(_c(str(t.get("name") or "?"), "cyan"))
        cursor_row = len(rows) if n == cursor else cursor_row
        rows.append(table[n + 1])
        if sid in expanded:
            rows += _detail(s)
    return rows, cursor_row


def _lane(a, t0, now):
    """A bar on the shared time axis: `=` from the agent's start to its last write, `-` for the silence since."""
    span = max(now - t0, 1)
    started, last = _num(a.get("started")), _num(a.get("last_write"))
    if started is None or last is None:
        return _unknown()
    start = max(0, min(LANE_WIDTH - 1, int((started - t0) / span * LANE_WIDTH)))
    end = max(start + 1, min(LANE_WIDTH, int((last - t0) / span * LANE_WIDTH) + 1))
    tail = "-" * (LANE_WIDTH - end) if not a.get("finished") else ""
    return _c(" " * start + "=" * (end - start) + tail)


def _agent_flags(a):
    flags = a.get("flags") or {}
    parts = []
    if a.get("finished"):
        parts.append(_c("done", "dim"))
    if flags.get("stalled"):
        parts.append(_c("stalled", "red"))
    if flags.get("waiting_on_finished_child"):
        parts.append(_c("waits on finished child", "red"))
    if flags.get("orphan"):
        parts.append(_c("orphan", "yellow"))
    return [seg for i, part in enumerate(parts) for seg in (part if i == 0 else _c(" ") + part)]


def _agents(vis, now, cursor, all_agents, width):
    chosen = vis if all_agents else vis[cursor:cursor + 1]
    pairs = [(s, a) for _, _, s in chosen for a in s.get("agents") or []]
    if not pairs:
        return []
    starts = [_num(a.get("started")) for _, a in pairs if _num(a.get("started")) is not None]
    t0 = min(starts, default=now)
    cols = [("agent", 0, 24), ("flags", 1, 28), ("silent", 2, 6), ("elapsed", 3, 7), ("task", 4, 40), ("lane", 5, LANE_WIDTH),
            ("tokens", 6, 7), ("session", 7, 20)]
    rows = []
    for s, a in pairs:
        began, last = _num(a.get("started")), _num(a.get("last_write"))
        end = last if a.get("finished") and last is not None else now
        rows.append([_c("  " * max((_num(a.get("depth")) or 1) - 1, 0) + f"L{_count(a.get('depth') or 1)} {a.get('type') or '?'}"),
                     _agent_flags(a), _c(_dur(now - last) if last is not None else "?"),
                     _c(_dur(end - began) if began is not None else "?"), _c(a.get("description") or ""), _lane(a, t0, now),
                     _c(_count(a.get("tokens"))), _c(s.get("name") or "?")])
    title = "all sessions" if all_agents else (chosen[0][2].get("name") or "?")
    return [_c(f"AGENTS  {title}", "bold")] + _table(cols, rows, width)


def _messages(teams, width):
    rows = []
    for t in teams:
        m, name = t.get("messages"), t.get("name") or "?"
        if not isinstance(m, dict):
            if t.get("state") != "v1":
                rows.append(_c(name, "cyan") + _c("  messages ") + _unknown())
            continue
        held = _num(m.get("held"))
        rows.append(_c(name, "cyan") + _c(f"  msgs/h [{sparkline(m.get('hourly') or [])}]  last hour {_count(m.get('last_hour'))}"
                                           f"  broadcasts {_count(m.get('broadcasts_today'))}  delivered {_count(m.get('delivered_today'))}  ")
                    + _c(f"held {_count(held)}", "red" if held else None) + _c(f"  queued {_count(m.get('queued'))}"))
        senders = ", ".join(f"{n} {k}" for n, k in m.get("top_senders") or [])
        recipients = ", ".join(f"{n} {k}" for n, k in m.get("top_recipients") or [])
        rows.append(_c(f"  top senders {senders or '-'}   top recipients {recipients or '-'}", "dim"))
        last = [[_c("  "), _c(_clock(x.get("ts")), "dim"), _c(x.get("sender") or "?"), _c(x.get("kind") or "?", "cyan"),
                 _c(x.get("recipient") or "?"), _c(x.get("text") or "")] for x in m.get("last") or []]
        rows += _table([("", 0, 2), ("time", 0, 5), ("from", 1, 16), ("type", 2, 10), ("to", 1, 16), ("text", 3, 80)],
                       last, width, header=False)
    return [_c("MESSAGES", "bold")] + rows if rows else []


def _val(x):
    """A snapshot number as printed, or `?` when it is not one."""
    return "?" if _num(x) is None else str(x)


def _fixed(x, places):
    return "?" if _num(x) is None else f"{x:.{places}f}"


def _text(x):
    """A snapshot field as printed; only None is `?`, so a 0 or an empty name shows as it is."""
    return "?" if x is None else str(x)


def _dicts(items):
    """The dict entries of a list; anything else (a missing key, a wrong type, a junk entry) gives nothing."""
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


def _g(x):
    """A snapshot number in `:g` form (3.0 prints 3), the way `zone-tool job status` prints budget and limits; `?` when
    it is not a number."""
    return "?" if _num(x) is None else f"{x:g}"


def _waits(c):
    waits = c.get("waits")
    return waits if isinstance(waits, dict) else {}


def _active(c):
    return bool(_dicts(c.get("running")) or _dicts(c.get("queued")) or _num(_waits(c).get("n")) or _num(c.get("broken")))


def _hold(word, held, reading):
    """` HOLD <word>` in yellow while the runner reports that hold. A hold needs its reading: with the number
    unknown the header claims nothing about it."""
    return _c(f" HOLD {word}", "yellow") if held is True and _num(reading) is not None else []


def _runner_part(runner):
    """The runner's part of the header. The numbers and words are the first line of `zone-tool job status`; a runner
    that is not live gets no numbers, since collect reports none for it."""
    if runner.get("state") != "live":
        beat = f" (last beat {_dur(runner.get('beat_age_s'))} ago)" if runner.get("state") == "stale" else ""
        return _c(f"  no live runner{beat}", "yellow")
    return (_c(f"  budget {_g(runner.get('used'))}/{_g(runner.get('budget'))}"
               f"  load {_fixed(runner.get('load'), 1)}/{_g(runner.get('load_max'))}"
               f"  swap {_fixed(runner.get('swap'), 2)}/{_g(runner.get('swap_max'))}")
            + _hold("dev", runner.get("swap_hold"), runner.get("swap"))
            + _hold("load", runner.get("load_hold"), runner.get("load")))


def _queue_header(queue, runner, unknown):
    row = _c("BUILDS", "bold") + _runner_part(runner)
    # `queue ?` rides on a panel that shows for another reason: a deck on a checkout with no queue folder stays quiet.
    row += _c("  queue ?", "yellow") if queue.get("state") == "?" else []
    return row + (_c(f"  unreadable {_count(unknown)}", "yellow") if unknown else [])


def _running_row(job):
    # The worktree is last so the width clip drops it first.
    return (_c(f"    running  {_text(job.get('kind'))}  {_text(job.get('team'))}  {_text(job.get('session'))}  "
               f"cost {_fixed(job.get('cost'), 1)}  {_dur(job.get('running_s'))}")
            + (_c("  pid gone", "red") if job.get("pid_alive") is False else [])
            + _c(f"  {_text(job.get('worktree'))}"))


def _queued_row(job):
    return (_c(f"    #{_text(job.get('position'))}  {_text(job.get('kind'))}  {_text(job.get('team'))}  "
               f"{_text(job.get('session'))}  waiting {_dur(job.get('waiting_s'))}  "
               f"start {_clock(job.get('estimated_start'))}")
            + (_c(f"  held {job['hold']}", "yellow") if job.get("hold") else [])
            + _c(f"  {_text(job.get('worktree'))}"))


def _class_rows(c):
    """A class's summary row, then its running jobs and its queued jobs in the order collect gave them."""
    running, queued, waits = _dicts(c.get("running")), _dicts(c.get("queued")), _waits(c)
    n = _num(waits.get("n")) or 0
    span = f": median {_dur(waits.get('median_s'))} max {_dur(waits.get('max_s'))}" if n > 0 else ""
    ceiling = "-" if c.get("ceiling") == 0 else _val(c.get("ceiling"))
    row = _c(f"  {_text(c.get('class'))}  running {len(running)}/{ceiling}  guaranteed {_val(c.get('guaranteed'))}  "
             f"queued {len(queued)}  waits {_g(waits.get('window_h'))}h {_count(n)}{span}")
    broken = _num(c.get("broken")) or 0
    row += _c(f"  broken {_count(broken)}", "red") if broken > 0 else []
    return [row] + [_running_row(j) for j in running] + [_queued_row(j) for j in queued]


def _builds(builds):
    queue = builds.get("queue")
    queue = queue if isinstance(queue, dict) else {}
    runner = queue.get("runner") if isinstance(queue.get("runner"), dict) else {}
    classes = [c for c in _dicts(queue.get("classes")) if _active(c)]
    unknown = _num(queue.get("unknown")) or 0
    warms, largest = builds.get("warms") or [], builds.get("largest") or []
    if not (classes or unknown or runner.get("state") == "live" or warms or largest):
        return []
    rows = [_queue_header(queue, runner, unknown)]
    for c in classes:
        rows += _class_rows(c)
    rows += [_c(f"  warm  {w.get('state') or '?'}  {_dur(w.get('elapsed_s'))}  {w.get('worktree') or '?'}") for w in warms]
    rows += [_c(f"  largest  {_gb(x.get('size_gb'))}  {x.get('part') or '?'}  {x.get('path') or '?'}", "dim") for x in largest]
    return rows


def _tail(path, n=40):
    path = str(path or "?")
    return path if len(path) <= n else "…" + path[-(n - 1):]


def _disk(teams, snap, now):
    with_disk = [t for t in teams if isinstance(t.get("disk"), dict)]
    if not with_disk:
        return []
    at = _num(snap.get("disk_at"))
    free = _num((snap.get("volume") or {}).get("free_gb"))
    scanned = f"{_dur(now - at)} ago" if at is not None else "?"
    low = free is not None and free < DISK_RED_GB
    rows = [_c("DISK", "bold") + _c(f"  scanned {scanned}  volume free ") + (_c(_gb(free), "red" if low else None) if free is not None else _unknown())]
    for t in with_disk:
        d = t["disk"]
        rows.append(_c(t.get("name") or "?", "cyan") + _c(f"  {_gb(d.get('size_gb'))}"))
        for w in d.get("worktrees") or []:
            parts = w.get("parts") or {}
            sizes = "  ".join(f"{p} {_gb(parts[p])}" for p in BUILD_PARTS if p in parts)
            rows.append(_c(f"  {_gb(w.get('size_gb')):>7}  {_tail(w.get('path'))}  {sizes}"))
    return rows


def _alerts(alerts, height):
    if not alerts:
        return []
    shown = alerts if height is None else alerts[:ALERT_ROWS]
    rows = [_c("ALERTS", "bold") + (_c(f"  +{len(alerts) - len(shown)} more", "dim") if len(shown) < len(alerts) else [])]
    for a in shown:
        rows.append(_c(f"  {_clock(a.get('since'))}  {a.get('text') or a.get('kind') or '?'}",
                       "red" if a.get("kind") in RED_KINDS else "yellow"))
    return rows


def _window(body, cursor_row, room):
    """The `room` rows of `body` that keep the cursor row on screen."""
    if room >= len(body):
        return body
    first = max(0, min(cursor_row - room // 2, len(body) - room))
    return body[first:first + room]


def render(snap, width, *, cursor=0, expanded=None, all_agents=False, team_filter=None, alert_log=None, height=None):
    """The whole screen as rows of (text, colour) segments, every row at most `width` characters. `expanded` is
    a set of session ids ("team/key"); `alert_log` is the AlertLog's list (else the snapshot's own alerts). With
    `height`, the middle is scrolled to keep the cursor row visible and the alerts strip stays at the bottom."""
    snap = snap or {}
    now = _num(snap.get("at")) or 0
    teams = _teams(snap, team_filter)
    vis = visible(snap, team_filter)
    cursor = max(0, min(cursor, len(vis) - 1))
    sessions, cursor_row = _sessions(vis, now, cursor, expanded or (), width) if vis else ([], 0)
    top = _title(snap, now, team_filter) + _fleet(teams, snap, width)
    body = (top + sessions + _agents(vis, now, cursor, all_agents, width) + _messages(teams, width)
            + _builds(snap.get("builds") or {}) + _disk(teams, snap, now))
    alerts = _alerts(snap.get("alerts") if alert_log is None else alert_log, height)
    if height is not None:
        body = _window(body, cursor_row + len(top), max(height - len(alerts), 1))
    return [_clip(row, width) for row in body + alerts]


def _colour_attrs(curses):
    """Colour name -> curses attribute, on the terminal's 16-colour palette (default background)."""
    curses.start_color()
    curses.use_default_colors()
    attrs = {"dim": curses.A_DIM, "bold": curses.A_BOLD, None: curses.A_NORMAL}
    for pair, (name, colour) in enumerate((("red", curses.COLOR_RED), ("green", curses.COLOR_GREEN),
                                           ("yellow", curses.COLOR_YELLOW), ("cyan", curses.COLOR_CYAN)), 1):
        curses.init_pair(pair, colour, -1)
        attrs[name] = curses.color_pair(pair)
    return attrs


def draw(stdscr, rows):
    """Put rows on the curses screen, clipped to its size; colours map to the 16-colour palette."""
    import curses
    attrs = _colour_attrs(curses)
    height, width = stdscr.getmaxyx()
    stdscr.erase()
    for y, row in enumerate(rows[:height]):
        x = 0
        # One column short: curses raises when a write reaches the bottom-right cell.
        for text, colour in _clip(row, width - 1):
            stdscr.addstr(y, x, text, attrs[colour])
            x += len(text)
    stdscr.refresh()
