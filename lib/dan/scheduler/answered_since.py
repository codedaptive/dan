"""answered_since: whether a transcript shows a model answer stamped at or after a time."""
from dan.timefmt.epoch import epoch
from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def answered_since(files, path, since: float) -> bool:
    """True when any `assistant` record in the tail with a model other than `<synthetic>` is stamped at or after since,
    whatever follows it. False with no transcript."""
    if isinstance(path, TurnSource):
        turn = path.turn(files)
        return turn is not None and turn.answer_at is not None and turn.answer_at >= since
    return _claude_answered(TurnSource.lines(files, path) or [], since)


def _claude_answered(lines, since):
    for r in decoded(reversed(lines)):
        if r.get("type") != "assistant":
            continue
        model = (r.get("message") or {}).get("model")
        at = epoch(r.get("timestamp"))
        if model and model != "<synthetic>" and at is not None and at >= since:
            return True
    return False
