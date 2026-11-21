"""Runtime.refresh_idle: an idle session with a big context refreshed while its cache is warm."""
from ..store import RUNTIME
from .constants import READY
from .transcript_usage import transcript_usage


REFRESH_COMMANDS = ("/refocus", "/prepare-for-compact",
                    "/compact Keep the Refocus report and the handoff above verbatim as the working state. "
                    "Summarize everything before them in a few lines.",
                    "/recover-from-compact")


def refresh_idle(self, status, pending, st, now, held, sessions):
    """An idle session with a big context is refreshed while its 1-hour cache is still warm (Bob, 2026-11-09):
    /refocus, /prepare-for-compact, /compact, /recover-from-compact, queued as runtime commands that the loop
    types one per turn. Only when: idle (herdr idle or done) and its transcript's last record is between
    refresh_idle_min (50) and refresh_cold_min (58) old, so the cache is warm for all four; its last turn's
    context is at least refresh_min_tokens (150,000); no mail queued or held for it; no subagent view, unsent
    text or awaited turn; not held; not in refresh_skip; and, after an earlier refresh, a [codeteam] prompt has
    run since (one refresh per stretch of work). Returns the sessions it queued."""
    cfg = self.team.cfg
    idle_s = float(cfg.get("refresh_idle_min", 50)) * 60
    if idle_s <= 0:
        return []
    cold_s = float(cfg.get("refresh_cold_min", 58)) * 60
    min_tok = int(cfg.get("refresh_min_tokens", 150_000))
    skip = set(cfg.get("refresh_skip", []))
    cmds = cfg.get("refresh_commands") or REFRESH_COMMANDS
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
        last, ctx, prompt = transcript_usage(p)
        if last is None or not (idle_s <= now - last < cold_s) or ctx < min_tok:
            continue
        if rec.get("refreshed_at") and not (prompt and prompt > rec["refreshed_at"]):
            continue
        for c in cmds:
            self.store.add("runtime", "codeteam", RUNTIME, s.display, s.key, c)
        st.setdefault(k, {}).update({"refreshed_at": now, "refresh_ctx": ctx})
        self.log(f"{s.display}: idle {(now - last) / 60:.0f} min at {ctx // 1000}k tokens; refresh queued "
                 f"({', '.join(c.split()[0] for c in cmds)})")
        queued.append(k)
    return queued
