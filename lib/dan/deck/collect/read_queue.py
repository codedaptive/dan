"""read_queue: the build queue panel's view: each class's running and queued jobs, waits and broken
count."""
import statistics
from pathlib import Path

from .read_job import QUEUE_CLASSES, read_job
from .read_queue_config import read_queue_config
from .read_runner import read_runner

# Why a queued job is held back: its warm is running, or the load or swap guard is on.
HOLDS = ("warm", "load", "swap")
# The longest window of the per-class wait statistics and broken counts: the last day. queue.toml's
# retention_hours narrows it, since the runner removes finished jobs older than that.
WAIT_WINDOW_S = 86400


def _queue_jobs(ports, queue_dir):
    """(the readable jobs, the count of *.json files that are not jobs) in the queue folder; raises OSError when the
    folder cannot be listed. Only *.json names are read: a name starting with a dot or ending .tmp (the runner's
    temporary file before its rename), a lock and a log are skipped, not counted."""
    jobs, unknown = [], 0
    for f in sorted(Path(queue_dir) / name for name in ports.files.list_folder(queue_dir)):
        if f.suffix != ".json" or f.name.startswith("."):
            continue
        job = read_job(ports, f)
        if job is None:
            unknown += 1
        else:
            jobs.append(job)
    return jobs, unknown


def _since(now, then):
    return None if then is None else now - then


def _running_order(job):
    """Running jobs oldest start first, those without a start last, the ticket breaking ties."""
    return (job["started"] is None, job["started"] or 0, job["ticket"])


def _waiting_order(job):
    """Queued jobs as the runner numbered them: by the position in the file, then oldest submit, then ticket; a job
    without either goes after those with it."""
    return (job["position"] is None, job["position"] or 0, job["submitted"] is None, job["submitted"] or 0,
            job["ticket"])


def _waits(jobs, now, window_s):
    """The wait statistics over jobs (of any state) that started inside the window."""
    waits = [max(j["started"] - j["submitted"], 0) for j in jobs
             if j["started"] is not None and j["submitted"] is not None and now - window_s <= j["started"] <= now]
    return {"n": len(waits), "median_s": statistics.median(waits) if waits else None, "max_s": max(waits, default=None),
            "window_h": window_s / 3600}


def _queue_class(cls, jobs, config, alive_pids, now):
    mine = [j for j in jobs if j["class"] == cls]
    running = [{**j, "running_s": _since(now, j["started"]),
                "pid_alive": None if alive_pids is None else j["pid"] in alive_pids}
               for j in sorted((j for j in mine if j["state"] == "running"), key=_running_order)]
    queued = [{**j, "waiting_s": _since(now, j["submitted"])}
              for j in sorted((j for j in mine if j["state"] == "queued"), key=_waiting_order)]
    # The runner removes finished jobs after retention_hours, so a retention shorter than a day leaves only that
    # much of the day to count.
    window_s = min(WAIT_WINDOW_S, config["retention_hours"] * 3600)
    broken = [j for j in mine if j["state"] == "broken" and j["finished"] is not None
              and now - window_s <= j["finished"] <= now]
    return {"class": cls, **config["classes"][cls], "held": {h: sum(q["hold"] == h for q in queued) for h in HOLDS},
            "running": running, "queued": queued, "waits": _waits(mine, now, window_s), "broken": len(broken)}


def read_queue(ports, queue_dir, config_path, alive_pids, now):
    """One build queue for the snapshot: the count of *.json files that are not jobs, the runner's state
    (read_runner, from queue-runner.json beside the queue folder) and its classes, each with its guaranteed and
    ceiling counts, its running and queued jobs, how many queued jobs are held for each reason, wait statistics and
    broken count. None when queue_dir is missing or cannot be listed, or holds no readable job of any state and its
    runner is not live, so the deck shows no row for it; an empty folder with a live runner still gives its row, so
    the runner's budget and guards stay in view. A running job whose pid is not in alive_pids is flagged
    (pid_alive), never acted on. Queued jobs are in the order of the position the runner wrote into each file. Only
    reads."""
    try:
        jobs, unknown = _queue_jobs(ports, queue_dir)
    except OSError:
        return None
    runner = read_runner(ports, Path(queue_dir).parent / "queue-runner.json", alive_pids, now)
    if not jobs and runner["state"] != "live":
        return None
    config = read_queue_config(ports, config_path)
    return {"unknown": unknown, "runner": runner,
            "classes": [_queue_class(cls, jobs, config, alive_pids, now) for cls in QUEUE_CLASSES]}
