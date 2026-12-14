"""Every readable job, oldest first."""
from dan.zone.read_job import read_job
from dan.zone.storage import matches


def read_jobs(q, *, ports):
    """Every readable job, oldest first. Dot-files (the lock, the temp file of a write in flight) are not jobs."""
    jobs = (read_job(q, p.stem, ports=ports) for p in matches(q, "*.json", ports=ports) if not p.name.startswith("."))
    return sorted((j for j in jobs if j), key=lambda j: j["submitted"])
