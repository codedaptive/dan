"""finished_turn: the last turn a transcript shows answered by a model (SPEC-api-retry-wait §2.1)."""

from dan.timefmt.epoch import epoch
from dan.transcripts.tail import decoded

from .turn_source import TurnSource


def finished_turn(files, path, tail=400_000):
    """(epoch, model) of the last `assistant` record whose model is not `<synthetic>`, or None when an assistant
    record with `isApiErrorMessage` comes after it: a turn that ended on an API error does not count."""
    if isinstance(path, TurnSource):
        turn = path.turn(files, tail)
        if turn is None or turn.error is not None or turn.answer_at is None:
            return None
        return turn.answer_at, turn.model
    for r in decoded(reversed(TurnSource.lines(files, path, tail) or [])):
        if r.get("type") != "assistant":
            continue
        if r.get("isApiErrorMessage"):
            return None
        model = (r.get("message") or {}).get("model")
        if model and model != "<synthetic>":
            return epoch(r.get("timestamp")), model
    return None
