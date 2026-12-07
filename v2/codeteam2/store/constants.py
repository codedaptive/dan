"""The store's constants that several files read: RUNTIME (the store's methods, cli, scheduler) and the
flags bits (scheduler)."""


# A runtime command (/compact, the resume line, /exit) travels as a message of this kind:
# delivered exactly like a message, but its body is typed as is.
RUNTIME = "RUNTIME"

# flags bits. Assigned: bits 0 and 1. Never reuse a bit, never bit 63.
# bit 0: the orchestrator has been told this message's prompts started no turn ("could not get #N").
#        Set on the row so a message is named in a NOTE once, across releases and loop restarts; an episode
#        whose messages all carry it posts no NOTE (DECISIONS 106).
FLAG_NO_TURN_NOTED = 1 << 0
# bit 1: a message that never starts its session: it waits while the session is absent and is delivered once it
#        runs. Set by say --no-wake,
#        the orchestrator's `all` and v1 `all`.
FLAG_NO_WAKE = 1 << 1
