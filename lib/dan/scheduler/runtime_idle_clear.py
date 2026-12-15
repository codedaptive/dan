"""Runtime.idle_clear: in clear mode an idle session's work goes to a handoff in moot, then the session is cleared."""
from dan.model.scheduler import READY

from .background_tasks import background_tasks
from .compact_instead import compact_instead
from .constants import REFRESH_COMMANDS
from .handoff_read_back import handoff_read_back
from .last_own_line import last_own_line
from .last_turn_end import last_turn_end
from .missing_commands import missing_commands
from .moot_answers import moot_answers
from .prepare_point import launch_context, prepare_point
from .queue_refresh import queue_refresh
from .transcript_usage import transcript_usage

# The least context worth a handoff (Bob, creator #7469): below it a session is left alone, and a lane is left to
# plan's idle exit.
CLEAR_MIN_TOKENS = 50_000

# Every command a clear types (/clear is built in): a lane's /seat-resume is the first prompt of its next start.
_CLEAR_COMMANDS = ("/refocus", "/start-clean", "/clear", "/seat-resume")


def idle_clear(self, status, pending, st, now, held, sessions):
    """Clear mode's two steps, each recorded on the session (st[k]["idle_clear"] = {"key", "at"} between them).
    Only a ready session with nothing queued or held for it that is not held is looked at; a held one mid-clear
    keeps its record until the hold lifts. Start: a session idle refresh_idle_min (50) by its transcript's last
    record (a keep_awake session: since its last own line), or at once when its context has reached the hook's 70%
    point without a recorded warning (prepare_point), nothing queued, no view, draft, awaited
    turn, no-turn episode, pending stop, background hold or background task, not in refresh_skip, context at least
    CLEAR_MIN_TOKENS, and not refreshed or cleared since its last [codeteam] prompt, gets /refocus and
    `/start-clean <key>` when moot answers for it, otherwise the refresh (compacting instead). When a command the
    clear types (_CLEAR_COMMANDS) has no file the session can see, no clear starts: staff gets the refresh when its own
    commands have files (else nothing; queue_refresh logs it), a lane
    nothing (plan's idle exit ends it), logged once per idle stretch. Finish: once that turn has ended with nothing awaited and no
    background task running, a handoff read back from moot clears a staff seat (/clear, `/seat-resume <key>`) and
    ends a lane (an idle stop, its next start resuming the key); not read back, the refresh without /refocus.
    Fallbacks are logged only. Returns the sessions it acted on."""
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
    missing = missing_commands(self.files, _CLEAR_COMMANDS, s.cwd)
    if missing:
        return _no_clear(self, s, st, now, ctx, f"{idle}; no clear, missing command(s): "
                         + ", ".join(f"/{n}" for n in missing))
    if not moot_answers(self.files, self.ports.net, p):
        return queue_refresh(self, s, st, self.team.cfg.get("refresh_commands") or REFRESH_COMMANDS, now, ctx,
                             f"{idle}; moot did not answer, compacting instead")
    key = f"seat/{self.team.product}/{s.key}/handoff"
    if not queue_refresh(self, s, st, ("/refocus", f"/start-clean {key}"), now, ctx, f"{idle}; clear started"):
        return False
    st[s.key]["idle_clear"] = {"key": key, "at": now}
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
