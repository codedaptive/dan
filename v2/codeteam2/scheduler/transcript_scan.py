"""One scan of a transcript tail: turn state and the last [codeteam] prompt."""
# _tail_lines is read on the package at call time: test_deck_cache.py's patch of
# codeteam2.scheduler._tail_lines must catch any reread.
from .. import scheduler as _pkg
from .record_prompt import _record_prompt
from .record_state import _record_state


def _transcript_scan(path, tail=400_000):
    """Scan the transcript tail for turn state and the last [codeteam] prompt's epoch and text.
    The latest relevant record determines state; missing prompt fields are None."""
    import json
    lines = _pkg._tail_lines(path, tail)
    if lines is None:
        return "?", None, None
    state, prompt, prompt_text = None, None, None
    for line in reversed(lines):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if state is None:
            state = _record_state(r)
        if prompt is None:
            found = _record_prompt(r)
            if found is not None:
                prompt, prompt_text = found
        if state is not None and prompt is not None:
            break
    return state or "?", prompt, prompt_text
