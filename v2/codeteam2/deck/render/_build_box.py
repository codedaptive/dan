"""The `BUILDS · queue` box."""
from ._box import _box
from ._build_rows import _build_rows
from ._c import _c
from ._mapping import _mapping
from ._queue_jobs import _queue_jobs


def _build_box(builds, width, motion):
    rows = _build_rows(builds, width - 4, motion)
    if not rows:
        return []
    queue = _mapping(builds.get("queue"))
    _, running, queued = _queue_jobs(queue)
    right = _c(f"{len(running) + len(queued)} jobs", "dim")
    if queue.get("state") == "?":
        right += _c(" · queue ?", "amber")
    return _box(_c("BUILDS · queue", "green bold"), rows, width, "green", right)
