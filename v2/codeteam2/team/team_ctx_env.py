"""Team.ctx_env, bound in the class body in team/team.py."""
from .load_v1 import v1


def ctx_env(self, key, model):
    """CODETEAM_CTX_WINDOW (the zone guard's handoff point) and, for gpt-* sessions through MiniLLM,
    the real context window (v1's gpt_context_tokens, 2026-10-25)."""
    t = self.t
    gpt_ctx = t.m.get("gpt_context_tokens")
    is_gpt = str(model or "").lower().startswith("gpt-")
    env = {}
    if gpt_ctx and is_gpt:
        env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] = str(int(gpt_ctx))
    env["CODETEAM_CTX_WINDOW"] = str(v1.compaction_point(t, t.compact_window_of(key) or (
        int(gpt_ctx) if gpt_ctx and is_gpt else v1.default_ctx_window(model))))
    # The model and effort the session launched with, for the effort-mode hook (2026-10-31).
    env["CODETEAM_MODEL"] = str(model or "")
    env["CODETEAM_EFFORT"] = str(t.effort_of(key) or "")
    return env
