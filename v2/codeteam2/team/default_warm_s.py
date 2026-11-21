def default_warm_s(cache_ttl):
    """How long after its turn ends a session's prompt cache is still warm, with a margin: 55 min on
    the 1-hour cache (every codeteam-launched session since 2026-10-25, CTX1), 4 min on the 5-minute
    one. The spend analysis measured 85-97% of the prompt cached after 5+ min idle on the 1-hour cache."""
    return 3300 if str(cache_ttl) == "1h" else 240
