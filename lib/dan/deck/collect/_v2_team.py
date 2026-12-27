"""_v2_team: the row of a team on codeteam2: its flags, mail, milestones, task-list lines and session rows."""
from types import SimpleNamespace

from dan.model.team_session import team_session

from ._messages import _messages
from ._session_row import _session_row
from ._sig import _sig
from .cache import RECENT_END_S
from .read_state import read_state
from .team_flags import team_flags
from .team_milestones import team_milestones
from .team_task_lists import team_task_lists

TERMINALS_WAIT_S = 15


def _read_terminals(ports, ctx, session):
    job = ctx.terminal_jobs.get(session)
    if job is None:
        ctx.errors.append(f"terminals {session}: no hc socket")
        return None
    try:
        remaining = max(0, ctx.terminals_started + TERMINALS_WAIT_S - ports.clock.monotonic())
        return {t.address: t for t in job.result(timeout=remaining) if t.state == "live"}
    except TimeoutError:
        ctx.errors.append(f"terminals {session}: no answer in {TERMINALS_WAIT_S} s")
    except Exception as e:
        ctx.errors.append(f"terminals {session}: {e}")
    return None


def _terminals_view(ports, ctx, session):
    key = ("terminals", session)
    if key not in ctx.views:
        ctx.views[key] = _read_terminals(ports, ctx, session)
    return ctx.views[key]


def _seat_status(view, rec):
    """The status of the terminal whose address the seat's state record holds: "?" without a list, "absent" when the
    seat ended or its terminal is not live, "unknown" when the terminal has reported nothing."""
    if view is None:
        return "?"
    terminal = None if rec.get("ended_at") else view.get(rec.get("address"))
    if terminal is None:
        return "absent"
    return terminal.status.state if terminal.status else "unknown"


def _recent_index(messages):
    """The recent messages' positions by target and by sender: one pass over them per team, not per session."""
    to, by = {}, {}
    for i, m in enumerate((messages or {}).get("recent", [])):
        to.setdefault(m["target"], []).append(i)
        by.setdefault(m["sender"], []).append(i)
    return to, by


def _listed(rec, status, now):
    """A session that is not absent, or one that ended within the hour and has a session id."""
    return status != "absent" or bool(rec.get("sid") and now - (rec.get("state_since") or 0) < RECENT_END_S)


def _team_sessions(ports, cache, path, t2):
    """(t2.sessions(), t2.keep_awake()), listed again when team.json's (mtime_ns, size) changes or it cannot be stat'ed:
    both come from the manifest (its change rebuilds the whole entry, _load_team) and team.json. A lane repo's name
    comes from its git config, which is not watched: a changed origin shows after team.json or the manifest
    next changes."""
    entry = cache.teams[str(path)]
    sig = _sig(ports, t2.home / "team.json")
    if entry.get("sessions", (None,))[0] != sig or sig is None:
        entry["sessions"] = (sig, t2.sessions(), t2.keep_awake())
    return entry["sessions"][1:]


def _state_file(ports, cache, path):
    """read_state, parsed again only when the file's (mtime_ns, size) changed (always, when it cannot be stat'ed)."""
    sig = _sig(ports, path)
    hit = cache.states.get(str(path))
    if not hit or hit[0] != sig or sig is None:
        hit = cache.states[str(path)] = (sig, read_state(ports, path))
    return hit[1]


def _v2_team(ports, ctx, path, v1t, t2):
    state = _state_file(ports, ctx.cache, t2.dir / "state.json") or {}
    messages = ctx.cache.every(("messages", str(t2.dir)), ctx.now, 5, lambda: _messages(ports, ctx, t2.dir / "messages.db"))
    sessions, keep_awake = _team_sessions(ports, ctx.cache, path, t2)
    team_ctx = SimpleNamespace(t2=t2, messages=messages, recent=_recent_index(messages), keep_awake=keep_awake)
    view = _terminals_view(ports, ctx, team_session(t2.product))
    rows = []
    for s in sessions:
        rec = state.get(s.key) or {}
        status = _seat_status(view, rec)
        if _listed(rec, status, ctx.now):
            since = rec.get("state_since") if rec.get("status") == status else None
            rows.append(_session_row(ports, ctx, team_ctx, s, rec, status, since))
    running = [r for r in rows if r["herdr"]["status"] not in ("absent", "?")]
    milestones = ctx.cache.every(("milestones", str(t2.dir)), ctx.now, 5,
                                 lambda: team_milestones(ports, t2.cfg, t2.product, ctx.tasks))
    task_lists = ctx.cache.every(("task_lists", str(t2.dir)), ctx.now, 5, lambda: team_task_lists(t2, ctx.now))
    return {"name": t2.product, "manifest": str(path), "home": str(v1t.home), "root": str(v1t.root),
            **team_flags(ports, v1t.home, ctx.now), "cap": t2.cap, "running": len(running),
            "lanes_running": sum(r["role"] == "lane" for r in running),
            "mail_waiting": messages and messages["queued"] + messages["held"],
            "broadcasts_waiting": messages and messages["broadcasts_waiting"],
            "msgs_last_hour": messages and messages["last_hour"],
            "messages": messages and {k: v for k, v in messages.items() if k != "recent"},
            "sessions": rows, **milestones, **task_lists}
