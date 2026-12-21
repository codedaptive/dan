from __future__ import annotations


def pool_jobs(jobs: list[dict]) -> list[dict]:
    """Running jobs charged to the shared budget, excluding the quick and long lanes."""
    return [j for j in jobs if j.get("state") == "running" and j.get("guarantee") not in ("quick", "long")]
