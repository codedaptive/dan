"""Runtime.idle_clear: in clear mode an idle session's work goes to a handoff in moot, then the session is cleared."""
from dan.model.scheduler import READY

from .background_tasks import background_tasks
from .command_roots import command_roots
from .compact_instead import compact_instead
from .handoff_read_back import handoff_read_back
from .last_own_line import last_own_line
from .last_turn_end import last_turn_end
from .missing_commands import missing_commands
from .moot_answers import moot_answers
from .prepare_point import launch_context, prepare_point
from .queue_refresh import queue_refresh
from .team_refresh_commands import team_refresh_commands
from .transcript_usage import transcript_usage

CLEAR_MIN_TOKENS = 50_000

_CLEAR_COMMANDS = ("/refocus", "/start-clean", "/clear", "/seat-resume")


def idle_clear(self, status, pending, st, now, held, sessions):
    idle_s = float(self.team.cfg.get("refresh_idle_min", 50)) * 60
    if idle_s <= 0:
        return []
    acted = []
    for k, s in sessions.items():
        rec = st.get(k, {})
        if status.get(k) not in READY or k in held or self.store.pending(k, held=True):
            continue
        p = self.transcript(rec)
        if not p:
            continue
        if _finish(self, s, st, p, now) if rec.get("idle_clear") else _begin(self, s, st, p, now, idle_s, pending):
            acted.append(k)
    return acted


def _begin(self, s, st, p, now, idle_s, pending):
    """Step 1: the handoff asked for, or the refresh when moot does not answer. True when it queued either."""
    rec = st.get(s.key, {})
    if not _quiet(self, s, rec, now, pending):
        return False
    last, ctx, prompt = transcript_usage(self.files, p)
    if s.key in getattr(self.team, "keep_awake", lambda: set())():
        last = last_own_line(self.files, p) or last
    if last is None or ctx < CLEAR_MIN_TOKENS:
        return False
    if now - last < idle_s and ctx < prepare_point(
            self.ports, launch_context(self.files, self.team.dir / "launch" / f"{s.key}.sh")):
        return False
    if rec.get("refreshed_at") and not (prompt and prompt > rec["refreshed_at"]):
        return False
    if background_tasks(self.files, p, rec.get("starting_at")):
        return False
    idle = f"idle {(now - last) / 60:.0f} min at {ctx // 1000}k tokens"
    missing = missing_commands(self.files, _CLEAR_COMMANDS, command_roots(self, s))
    if missing:
        return _no_clear(self, s, st, now, ctx, f"{idle}; no clear, missing command(s): "
                         + ", ".join(f"/{n}" for n in missing))
    if not moot_answers(self.files, self.ports.net, p):
        return queue_refresh(self, s, st, team_refresh_commands(self), now, ctx,
                             f"{idle}; moot did not answer, compacting instead")
    key = f"seat/{self.team.product}/{s.key}/handoff"
    if not queue_refresh(self, s, st, ("/refocus", f"/start-clean {key}"), now, ctx, f"{idle}; clear started"):
        return False
    st[s.key]["idle_clear"] = {"key": key, "at": now}
    return True


def _no_clear(self, s, st, now, ctx, why):
    if s.kind != "lane":
        return queue_refresh(self, s, st, team_refresh_commands(self), now, ctx,
                             f"{why}; compacting instead")
    st.setdefault(s.key, {})["refreshed_at"] = now
    self.log(f"{s.display}: {why}; left to the idle exit")
    return False


def _quiet(self, s, rec, now, pending):
    """Nothing in the session's record stands in the way: not in refresh_skip, no mail queued, no background hold,
    subagent view, draft, awaited turn, no-turn episode or pending stop."""
    skip = set(self.team.cfg.get("refresh_skip", []))
    if s.key in skip or s.display in skip or pending.get(s.key) or (rec.get("bg_until") or 0) > now:
        return False
    return not any(rec.get(f) for f in ("view", "draft_since", "awaiting_turn", "no_turn", "stopping_at"))


def _finish(self, s, st, p, now):
    """Step 2, once a turn has ended since step 1 with nothing awaited and no background task running: clear or end
    the session when its handoff reads back from moot, else the refresh without /refocus. True when it acted."""
    rec = st[s.key]
    clear = rec["idle_clear"]
    if rec.get("awaiting_turn") or (last_turn_end(self.files, p) or 0) <= clear["at"] \
            or background_tasks(self.files, p, rec.get("starting_at")):
        return False
    key = clear["key"]
    if not handoff_read_back(self.files, self.ports.net, p, key, clear["at"]):
        compact_instead(self, s, st, now)
    elif s.kind == "lane":
        if self.stop(s, st, "idle"):
            st[s.key]["seat_resume"] = key
    else:
        queue_refresh(self, s, st, ("/clear", f"/seat-resume {key}"), now, rec.get("refresh_ctx"),
                      "handoff read back from moot; cleared")
    st[s.key].pop("idle_clear", None)
    st[s.key]["refreshed_at"] = now
    return True
