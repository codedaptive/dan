from __future__ import annotations

import math
from pathlib import Path

from dan.buildq.runner.constants import DEFAULT_CORES
from dan.buildq.runner.history import History
from dan.buildq.runner.job_cost import job_cost
from dan.buildq.runner.load_config import load_config
from dan.paths.queue_conf_path import queue_conf_path


def build_jobs(ports, q: Path, job: dict | None, cores: int | None, *, conf: Path | None = None) -> int:
    """The CODETEAM_BUILD_JOBS value for a job, or for an unticketed run (job None), which costs 1."""
    if conf is None:
        conf = queue_conf_path(ports.env, ports.cwd, q.parent / "queue.toml", ports.expand)
    cfg = load_config(ports, conf)
    if job is None:
        cost = 1
    else:
        cost = job.get("cost") or job_cost(job, cfg, History(ports.files, q.parent / "queue-history.jsonl"))
    jobs = max(2, math.ceil(float(cost) * (cores or DEFAULT_CORES) / max(1.0, float(cfg.budget))))
    if job and job.get("class") == "land":
        jobs = max(jobs, int(cfg.land_jobs))
    return jobs
