"""Runtime.refresh_idle: an idle session with a big context refreshed while its cache is warm."""
from dan.model.scheduler import READY

from .queue_refresh import queue_refresh
from .team_refresh_commands import team_refresh_commands
from .transcript_usage import transcript_usage


def refresh_idle(self, status, pending, st, now, held, sessions):
    cfg = self.team.cfg
    idle_s = float(cfg.get("refresh_idle_min", 50)) * 60
    if idle_s <= 0:
        return []
    cold_s = float(cfg.get("refresh_cold_min", 58)) * 60
    min_tok = int(cfg.get("refresh_min_tokens", 150_000))
    skip = set(cfg.get("refresh_skip", []))
    cmds = team_refresh_commands(self)
    queued = []
    for k, s in sessions.items():
        rec = st.get(k, {})
        if status.get(k) not in READY or k in held or k in skip or s.display in skip:
            continue
        if pending.get(k) or rec.get("view") or rec.get("draft_since") or rec.get("awaiting_turn") \
                or rec.get("no_turn") or rec.get("stopping_at"):
            continue
        if self.store.pending(k, held=True):
            continue
        p = self.transcript(rec)
        if not p:
            continue
        last, ctx, prompt = transcript_usage(self.files, p)
        if last is None or not (idle_s <= now - last < cold_s) or ctx < min_tok:
            continue
        if rec.get("refreshed_at") and not (prompt and prompt > rec["refreshed_at"]):
            continue
        if queue_refresh(self, s, st, cmds, now, ctx,
                         f"idle {(now - last) / 60:.0f} min at {ctx // 1000}k tokens; refresh queued", track=True):
            queued.append(k)
    return queued
