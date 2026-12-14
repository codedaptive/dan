"""Find a turn verdict and the latest team prompt independently."""
from .prompts import record_prompt
from .state import record_state
from .tail import decoded


def scan(lines):
    """Return state, raw timestamp and original prompt text. A missing timestamp can still identify mail."""
    state, stamp, text = None, None, None
    for record in decoded(reversed(lines)):
        if state is None:
            state = record_state(record)
        if text is None:
            text = record_prompt(record)
            if text is not None:
                stamp = record.get("timestamp")
        if state is not None and text is not None:
            break
    return state or "?", stamp, text
