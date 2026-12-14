"""The `BUILDS · queue` box."""
from ._box import _box
from ._build_rows import _build_rows
from ._c import _c
from ._dicts import _dicts
from ._queue_jobs import _queue_jobs


def _build_box(builds, width, motion):
    """The BUILDS box around _build_rows' rows, captioned on the right with the count of running and queued jobs over
    every queue in builds["queues"]. [] when _build_rows gives no rows."""
    rows = _build_rows(builds, width - 4, motion)
    if not rows:
        return []
    jobs = sum(len(running) + len(queued) for _, running, queued in map(_queue_jobs, _dicts(builds.get("queues"))))
    return _box(_c("BUILDS · queue", "green bold"), rows, width, "green", _c(f"{jobs} jobs", "dim"))
