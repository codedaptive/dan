from __future__ import annotations

from collections import Counter

from dan.buildq.runner.pool_jobs import pool_jobs


def pool_totals(jobs: list[dict]) -> tuple[Counter, float]:
    """(count, used) of the shared pool: its running jobs per class, and the sum of their costs."""
    pool = pool_jobs(jobs)
    return Counter(j.get("class") for j in pool), sum(j.get("cost") or 0 for j in pool)
