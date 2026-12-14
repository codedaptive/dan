"""Runtime.refresh_at_point: compact mode's refresh for a session that has reached the hook's 70% point."""
from dan.model.mail import RUNTIME
from dan.model.scheduler import READY

from .background_tasks import background_tasks
from .constants import REFRESH_COMMANDS
from .prepare_point import prepare_point
from .queue_refresh import queue_refresh
from .transcript_usage import transcript_usage


def refresh_at_point(self, status, st, now, held, sessions):
    """Compact mode's refresh at the hook's 70% point (SPEC-v2-idle-2026-11-28 §5.1): a session whose last assistant
    turn's context has reached prepare_point (read from its launch script, as clear mode reads it) gets
    refresh_commands as soon as herdr shows it ready with nothing running: no background hold (bg_until) or
    background task, subagent view, unsent text, awaited turn, no-turn episode or pending stop. Never a held session
    or one in refresh_skip, nor one with a runtime command already queued (compact-now's /compact is not doubled),
    and once per stretch of work: after a refresh, only once a [codeteam] prompt has run since. Waiting mail does not
    stop it (tick holds that mail behind it: refresh_in_progress). There is no idle wait, and refresh_cold_min and
    refresh_min_tokens do not apply; refresh_idle_min <= 0 turns it off with the refresh. Returns the sessions
    queued."""
    cfg = self.team.cfg
    if float(cfg.get("refresh_idle_min", 50)) <= 0:
        return []
    skip = set(cfg.get("refresh_skip", []))
    cmds = cfg.get("refresh_commands") or REFRESH_COMMANDS
    queued = []
    for k, s in sessions.items():
        rec = st.get(k, {})
        if status.get(k) not in READY or k in held or k in skip or s.display in skip or _running(rec, now):
            continue
        if any(m["kind"] == RUNTIME for m in self.store.pending(k)):
            continue
        p = self.transcript(rec)
        if not p:
            continue
        _, ctx, prompt = transcript_usage(self.files, p)
        if ctx < prepare_point(self.ports, self.team.dir / "launch" / f"{k}.sh"):
            continue
        if rec.get("refreshed_at") and not (prompt and prompt > rec["refreshed_at"]):
            continue
        if background_tasks(self.files, p, rec.get("starting_at")):
            continue
        if queue_refresh(self, s, st, cmds, now, ctx,
                         f"at {ctx // 1000}k tokens, the hook's 70% point; refresh queued", track=True):
            queued.append(k)
    return queued


def _running(rec, now):
    """Something in the session's record is running or waiting: a background hold, subagent view, draft, awaited
    turn, no-turn episode or pending stop."""
    if (rec.get("bg_until") or 0) > now:
        return True
    return any(rec.get(f) for f in ("view", "draft_since", "awaiting_turn", "no_turn", "stopping_at"))
