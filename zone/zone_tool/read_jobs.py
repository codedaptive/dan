"""Every readable job, oldest first."""
from zone_tool.read_job import read_job


def read_jobs(q):
    """Every readable job, oldest first. Dot-files (the lock, the temp file of a write in flight) are not jobs."""
    jobs = (read_job(q, p.stem) for p in q.glob("*.json") if not p.name.startswith("."))
    return sorted((j for j in jobs if j), key=lambda j: j["submitted"])
