"""The mail held back behind a held fresh message."""
from collections.abc import Iterable, Mapping


def held_fresh_barrier(rows: Iterable[Mapping[str, object]]) -> set[int]:
    """The ids of queued rows behind a held fresh row of the same session (target): a higher id than that session's
    first held fresh row. A refused fresh message is held until something changes for its session; the mail queued
    behind it waits for it, so none reaches the session before it, in a prompt or in a start's first prompt."""
    rows = list(rows)
    bar = {}
    for m in rows:
        if m["state"] == "held" and m["fresh"] == 1:
            bar[m["target"]] = min(m["id"], bar.get(m["target"], m["id"]))
    return {m["id"] for m in rows if m["state"] == "queued" and m["target"] in bar and m["id"] > bar[m["target"]]}
