from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def default_ctx_window(model):
    """The context window Claude Code uses for a session when codeteam sets no
    autoCompactWindow (2026-10-25). The zone guard prompts the handoff at 70% of it.
    Claude models (Sonnet 5+, Opus 4.7+, Haiku 5.5, Fable) have a native 1M window and
    compact at about 967k. A model ID Claude Code doesn't recognize, such as gpt-*
    through MiniLLM, is assumed to have 200k until CLAUDE_CODE_MAX_CONTEXT_TOKENS
    says otherwise."""
    m = (model or "").lower()
    if not m or m.startswith(("claude-", "sonnet", "opus", "haiku", "fable")):
        return 1000000
    return 200000
