"""Whether a session's terminal has completed a turn since its start."""
from collections.abc import Mapping

# herdr statuses that show a session has begun a turn: a start that reaches one has shown its first turn.
TURN_STATUSES = ("working", "blocked")


def turn_since_start(rec: Mapping, done_n: int | None, term) -> bool:
    """True when the terminal term has completed more turns (done_n) than it had at the start recorded in rec.
    herdr counts completed turns per terminal, so a start on another terminal counts from 0."""
    base = rec.get("start_completion") if rec.get("start_term") == term else 0
    return done_n is not None and done_n > (base or 0)
