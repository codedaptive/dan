"""Whether a session's start waits for another session's start to show its first turn."""
from collections.abc import Mapping

# Claude Code reads .claude/agents under a 3 s abort; on the abort it silently keeps the agent files read so far and
# caches that list for the whole process. A burst of starts makes each read slower, so starts go one at a time. A
# start whose first turn never shows holds the next one for at most this long.
START_STAGGER_S = 30


def start_held(st: Mapping[str, Mapping], key: str, now: float) -> str | None:
    """The key of the newest other session started less than START_STAGGER_S before now whose first turn has not
    shown, or None. A start made later in the same tick (stamped after now) holds too."""
    holders = [(rec["starting_at"], k) for k, rec in st.items()
               if k != key and rec.get("starting_at") and not rec.get("first_turn_seen")
               and now - rec["starting_at"] < START_STAGGER_S]
    return max(holders)[1] if holders else None
