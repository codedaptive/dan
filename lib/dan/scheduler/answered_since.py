"""answered_since: whether a transcript shows a model answer stamped at or after a time."""
from dan.team.read_tail import read_tail
from dan.timefmt.epoch import epoch
from dan.transcripts.tail import decoded


def answered_since(files, path, since: float) -> bool:
    """True when any `assistant` record in the tail with a model other than `<synthetic>` is stamped at or after since,
    whatever follows it. False with no transcript."""
    if not path:
        return False
    for r in decoded(reversed(read_tail(files, path, 400_000) or [])):
        if r.get("type") != "assistant":
            continue
        model = (r.get("message") or {}).get("model")
        at = epoch(r.get("timestamp"))
        if model and model != "<synthetic>" and at is not None and at >= since:
            return True
    return False
