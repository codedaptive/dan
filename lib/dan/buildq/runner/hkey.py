def hkey(job: dict) -> str:
    return job["key"] or "suite " + " ".join(job["command"])
