from pathlib import Path

from dan.buildq.read_json import read_json


def job_record(ports, job_file: Path | None, *, withdrawn: bool = False) -> dict:
    """The --record fields of a call that took its own ticket, from its job file; all null when no job was written.
    started is the first grant's start (first_started, else started), so a requeued job keeps when its command started.
    A job withdrawn before its command started (withdrawn, or neither in its file) has started and ran_s null and
    waited from submitted to finished."""
    job = (read_json(ports.files, job_file) if job_file else None) or {}
    submitted, finished = job.get("submitted"), job.get("finished")
    started = None if withdrawn else job.get("first_started", job.get("started"))
    return {"ticket": job_file.stem if job_file else None, "inherited": False, "submitted": submitted,
            "started": started, "finished": finished,
            "waited_s": _span(submitted, finished if started is None else started), "ran_s": _span(started, finished)}


def _span(start: float | None, end: float | None) -> float | None:
    return None if start is None or end is None else end - start
