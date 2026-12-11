"""finished_turn: the last turn a transcript shows answered by a model (SPEC-api-retry-wait §2.1)."""
import json

# _tail_lines is read on the package at call time, as last_epoch.py does.
from .. import scheduler as _pkg
from .last_epoch import _epoch


def finished_turn(path, tail=400_000):
    """(epoch, model) of the last `assistant` record whose model is not `<synthetic>`, or None when an assistant
    record with `isApiErrorMessage` comes after it: a turn that ended on an API error does not count."""
    for line in reversed(_pkg._tail_lines(path, tail) or []):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") != "assistant":
            continue
        if r.get("isApiErrorMessage"):
            return None
        model = (r.get("message") or {}).get("model")
        if model and model != "<synthetic>":
            return _epoch(r), model
    return None
