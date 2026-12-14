"""count_compactions: the compactions in a transcript's tail."""
from ._compaction import _compaction
from ._read_new import _read_new
from .cache import Cache


def count_compactions(ports, path, cache=None):
    """(compact_boundary records seen, partial): the last 64 KB on the first read, then only new bytes."""
    state = (cache or Cache()).follow.setdefault(("compactions", str(path)), {})
    try:
        records = _read_new(ports, state, path)
    except OSError:
        return 0, True
    state["count"] = state.get("count", 0) + sum(_compaction(r) for r in records)
    return state["count"], state["partial"]
