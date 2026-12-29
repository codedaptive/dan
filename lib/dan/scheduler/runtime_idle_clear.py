"""Clear an idle seat only if team memory returns a handoff written at or after the clear began."""
import math

from dan.model.team_memory_error import TeamMemoryError
from dan.policy.at_input import AT_INPUT
from dan.timefmt.utc import utc_epoch

from .background_tasks import background_tasks
from .compact_instead import compact_instead
from .constants import REFRESH_COMMANDS
from .last_own_line import last_own_line
from .last_turn_end import last_turn_end
from .missing_commands import missing_commands
from .prepare_point import launch_context, prepare_point
from .queue_refresh import queue_refresh
from .transcript_usage import transcript_usage
from .turn_source import TurnSource

CLEAR_MIN_TOKENS = 50_000
_CLEAR_COMMANDS = ("/refocus", "/start-clean", "/clear", "/seat-resume")


def idle_clear(self, status, pending, st, now, held, sessions):
    """Return the sessions acted on in either step of an idle clear. A held seat keeps its pending clear.
    Start: when team memory answers, queue /refocus and `/start-clean <key>` and save only the start time.
    If memory is unavailable, compact instead.
    Finish: if the handoff was written at or after the moment the clear began, to the second, clear staff
    (/clear and `/seat-resume <key>`) or end a lane for resume on its next start. Otherwise compact without
    repeating /refocus."""
    idle_s = float(self.team.cfg.get("refresh_idle_min", 50)) * 60
    if idle_s <= 0:
        return []
    acted = []
    for k, s in sessions.items():
        rec = st.get(k, {})
        if TurnSource.disabled(self, s, rec):
            continue
        if status.get(k) not in AT_INPUT or k in held or self.store.pending(k, held=True):
            continue
        p = self.transcript(rec)
        if not p:
            continue
        if _finish(self, s, st, p, now) if rec.get("idle_clear") else _begin(self, s, st, p, now, idle_s, pending):
            acted.append(k)
    return acted


def _begin(self, s, st, p, now, idle_s, pending):
    """Step 1: request a handoff by seat key or refresh if team memory does not answer. True if queued."""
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
    missing = missing_commands(self.files, _CLEAR_COMMANDS, s.cwd)
    if missing:
        return _no_clear(self, s, st, now, ctx, f"{idle}; no clear, missing command(s): "
                         + ", ".join(f"/{n}" for n in missing))
    return _request_handoff(self, s, st, now, ctx, idle)


def _request_handoff(self, s, st, now, ctx, idle):
    try:
        self.team.memory.handoff(s.key)
    except TeamMemoryError:
        return queue_refresh(self, s, st, self.team.cfg.get("refresh_commands") or REFRESH_COMMANDS, now, ctx,
                             f"{idle}; team memory did not answer, compacting instead")
    if not queue_refresh(self, s, st, ("/refocus", f"/start-clean {s.key}"), now, ctx, f"{idle}; clear started"):
        return False
    st[s.key]["idle_clear"] = {"at": now}
    return True


def _no_clear(self, s, st, now, ctx, why):
    """A clear that could not finish is not started: staff gets the refresh (compacting instead) when its own
    commands have files, else nothing (queue_refresh logs it); a lane gets
    nothing and is left to plan's idle exit, with refreshed_at set so the line is logged once per idle stretch.
    True when the refresh was queued."""
    if s.kind != "lane":
        return queue_refresh(self, s, st, self.team.cfg.get("refresh_commands") or REFRESH_COMMANDS, now, ctx,
                             f"{why}; compacting instead")
    st.setdefault(s.key, {})["refreshed_at"] = now
    self.log(f"{s.display}: {why}; left to the idle exit")
    return False


def _quiet(self, s, rec, now, pending):
    """Nothing in the session's record stands in the way: not in refresh_skip, no mail queued, no background hold,
    subagent view, awaited turn, no-turn episode or pending stop."""
    skip = set(self.team.cfg.get("refresh_skip", []))
    if s.key in skip or s.display in skip or pending.get(s.key) or (rec.get("bg_until") or 0) > now:
        return False
    return not any(rec.get(f) for f in ("view", "awaiting_turn", "no_turn", "stopping_at"))


def _read_back(memory, key, started_at):
    try:
        after = memory.handoff(key)
    except TeamMemoryError:
        return False
    written_at = utc_epoch(after.written_at) if after is not None else None
    return written_at is not None and written_at >= math.ceil(started_at)


def _finish(self, s, st, p, now):
    """Step 2, once a turn has ended since step 1 with nothing awaited and no background task running: clear or end
    the session if the handoff was written at or after the moment the clear began, to the second.
    Otherwise refresh without /refocus.
    True when it acted."""
    rec = st[s.key]
    clear = rec["idle_clear"]
    if rec.get("awaiting_turn") or (last_turn_end(self.files, p) or 0) <= clear["at"] \
            or background_tasks(self.files, p, rec.get("starting_at")):
        return False
    if not _read_back(self.team.memory, s.key, clear["at"]):
        compact_instead(self, s, st, now)
    elif s.kind == "lane":
        if self.stop(s, st, "idle"):
            st[s.key]["seat_resume"] = s.key
    else:
        queue_refresh(self, s, st, ("/clear", f"/seat-resume {s.key}"), now, rec.get("refresh_ctx"),
                      "handoff read back; cleared")
    st[s.key].pop("idle_clear", None)
    st[s.key]["refreshed_at"] = now
    return True
