"""The build queue's classes, running jobs and queued jobs."""
from ._dicts import _dicts


def _queue_jobs(queue):
    classes = _dicts(queue.get("classes"))
    running = [j for c in classes for j in _dicts(c.get("running"))]
    queued = [j for c in classes for j in _dicts(c.get("queued"))]
    return classes, running, queued
