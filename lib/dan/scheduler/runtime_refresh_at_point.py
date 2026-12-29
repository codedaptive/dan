"""Compaction at the seat's first turn end after a context warning."""
from dan.model.mail import RUNTIME
from dan.policy.at_input import AT_INPUT

from .prepare_point import context_warning, launch_context, prepare_point
from .queue_refresh import queue_compaction
from .transcript_usage import transcript_usage


def refresh_at_point(self, status, st, now, held, sessions, between=()):
    """Honor a warning once, even if usage has since fallen or no new mail prompt has run.
    Without a recorded warning, compact mode still checks the transcript at the configured point.
    A background hold protects a seat from exit, not from compaction."""
    cfg = self.team.cfg
    skip = set(cfg.get("refresh_skip", []))
    compact = getattr(self.team, "idle_mode", "compact") != "clear" and float(cfg.get("refresh_idle_min", 50)) > 0
    queued = []
    for k, s in sessions.items():
        rec = st.get(k, {})
        if k in held or (status.get(k) not in AT_INPUT and k not in between):
            continue
        if any(rec.get(f) for f in ("view", "awaiting_turn", "no_turn", "stopping_at")):
            continue
        if rec.get("refresh_mids"):
            continue
        env = launch_context(self.files, self.team.dir / "launch" / f"{k}.sh")
        warning = context_warning(self.files, env, k, rec.get("sid"))
        refreshed = rec.get("refreshed_at")
        if warning:
            if refreshed is not None and warning["prompted"] <= refreshed:
                continue
            ctx = warning.get("at")
        else:
            if not compact or k in skip or s.display in skip:
                continue
            p = self.transcript(rec)
            if not p:
                continue
            _, ctx, prompt = transcript_usage(self.files, p)
            if ctx < prepare_point(self.ports, env) or refreshed and not (prompt and prompt > refreshed):
                continue
        if any(m["kind"] == RUNTIME and m["body"].startswith("/compact") for m in self.store.pending(k)):
            continue
        st.setdefault(k, {}).update(queue_compaction(self.store, s, now, rec.get("harness")), refresh_ctx=ctx)
        self.log(f"{s.display}: context warning at {ctx} tokens; /compact and the resume line queued")
        queued.append(k)
    return queued
