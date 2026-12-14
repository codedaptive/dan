from __future__ import annotations


def pool_jobs(jobs: list[dict]) -> list[dict]:
    """The running jobs the shared pool counts: every running job not started by the quick lane, which runs outside
    the budget."""
    return [j for j in jobs if j.get("state") == "running" and j.get("guarantee") != "quick"]
