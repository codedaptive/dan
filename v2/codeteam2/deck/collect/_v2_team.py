"""_v2_team: the row of a team on codeteam2: its flags, mail, milestones, task-list lines and session rows."""
from types import SimpleNamespace

from ..team_milestones import team_milestones
from ..team_task_lists import team_task_lists
from ._messages import _messages
from ._no_git import _no_git
from ._session_row import _session_row
from ._sig import _sig
from ._start_herdr import _start_herdr
from .cache import RECENT_END_S
from .read_state import read_state
from .team_flags import team_flags


def _herdr_view(ctx, session):
    """The panes (label -> pane id) and agents of one herdr session, or None when herdr does not answer."""
    key = _start_herdr(ctx, session)
    if isinstance(ctx.views[key], list):
        panes, agents = ctx.views[key]
        try:
            panes, agents = panes.result().get("panes", []), agents.result().get("agents", [])
            ctx.views[key] = {"panes": {p["label"]: p["pane_id"] for p in panes if p.get("label")},
                              "by_pane": {a["pane_id"]: a for a in agents if a.get("pane_id")},
                              "by_name": {a["name"]: a for a in agents if a.get("name")}}
        except Exception as e:     # herdr's CLI, a timeout or a fake can fail in any way; the row shows "?"
            ctx.errors.append(f"herdr {session}: {e}")
            ctx.views[key] = None
    return ctx.views[key]


def _herdr_status(view, agent_name):
    """The scheduler's match: the pane labelled with the agent name, then that pane's agent; the agent's own name
    only when no pane carries the label."""
    if view is None:
        return "?"
    pane = view["panes"].get(agent_name)
    agent = view["by_pane"].get(pane) if pane else view["by_name"].get(agent_name)
    return (agent.get("agent_status") or "unknown") if agent else "absent"


def _recent_index(messages):
    """The recent messages' positions by target and by sender: one pass over them per team, not per session."""
    to, by = {}, {}
    for i, m in enumerate((messages or {}).get("recent", [])):
        to.setdefault(m["target"], []).append(i)
        by.setdefault(m["sender"], []).append(i)
    return to, by


def _listed(rec, status, now):
    """A session herdr shows, or one that ended within the hour and has a session id."""
    return status != "absent" or bool(rec.get("sid") and now - (rec.get("state_since") or 0) < RECENT_END_S)


def _team_sessions(cache, path, t2):
    """(t2.sessions(), t2.keep_awake()), listed again when team.json's (mtime_ns, size) changes or it cannot be stat'ed:
    both come from the manifest (its change rebuilds the whole entry, _load_team) and team.json. A lane repo's name
    comes from its git config, which is not watched: a changed origin shows after team.json or the manifest
    next changes."""
    entry = cache.teams[str(path)]
    sig = _sig(t2.t.team_file)
    if entry.get("sessions", (None,))[0] != sig or sig is None:
        with _no_git():
            entry["sessions"] = (sig, t2.sessions(), t2.keep_awake())
    return entry["sessions"][1:]


def _state_file(cache, path):
    """read_state, parsed again only when the file's (mtime_ns, size) changed (always, when it cannot be stat'ed)."""
    sig = _sig(path)
    hit = cache.states.get(str(path))
    if not hit or hit[0] != sig or sig is None:
        hit = cache.states[str(path)] = (sig, read_state(path))
    return hit[1]


def _v2_team(ctx, path, v1t, t2):
    # state.json every refresh (the spec's 2 s), parsed only when it changed.
    state = _state_file(ctx.cache, t2.dir / "state.json") or {}
    # Check messages.db every 5 s, the spec's cadence; _messages reuses the summary while db/WAL stats and minute match.
    messages = ctx.cache.every(("messages", str(t2.dir)), ctx.now, 5, lambda: _messages(ctx, t2.dir / "messages.db"))
    sessions, keep_awake = _team_sessions(ctx.cache, path, t2)
    tm = SimpleNamespace(t2=t2, messages=messages, recent=_recent_index(messages), keep_awake=keep_awake)
    view = _herdr_view(ctx, t2.herdr_session)
    rows = []
    for s in sessions:
        rec = state.get(s.key) or {}
        status = _herdr_status(view, s.agent)
        if _listed(rec, status, ctx.now):
            since = rec.get("state_since") if rec.get("status") == status else None
            rows.append(_session_row(ctx, tm, s, rec, status, since))
    running = [r for r in rows if r["herdr"]["status"] not in ("absent", "?")]
    # The milestone list every 5 s, like messages.db: {} (no key) unless `[v2] status_lists` is the boolean true.
    milestones = ctx.cache.every(("milestones", str(t2.dir)), ctx.now, 5,
                                 lambda: team_milestones(t2.cfg, t2.product, ctx.tasks))
    # Loop's `codeteam2 lists` lines, read at most every 5 s: they are pure reads of ~/.claude/tasks.
    # Loop's functions find ~/.claude/tasks themselves; collect's tasks_dir (ctx.tasks) does not reach them.
    task_lists = ctx.cache.every(("task_lists", str(t2.dir)), ctx.now, 5, lambda: team_task_lists(t2, ctx.now))
    return {"name": t2.product, "manifest": str(path), "home": str(v1t.home), "root": str(v1t.root),
            **team_flags(v1t.home, ctx.now), "cap": t2.cap, "running": len(running),
            "lanes_running": sum(r["role"] == "lane" for r in running),
            "mail_waiting": messages and messages["queued"] + messages["held"],
            "broadcasts_waiting": messages and messages["broadcasts_waiting"],
            "msgs_last_hour": messages and messages["last_hour"],
            "messages": messages and {k: v for k, v in messages.items() if k != "recent"},
            "disk": _state_file(ctx.cache, t2.dir / "deck" / "disk.json"), "sessions": rows, **milestones,
            **task_lists}
