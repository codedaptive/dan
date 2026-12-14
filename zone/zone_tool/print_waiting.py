"""Print where a job that has not ended stands, then the command to wait on it again."""
import time

from dan.timefmt.display import clock_text
from zone_tool.read_jobs import read_jobs


def print_waiting(q, job):
    if job["state"] == "queued":
        ahead = sum(1 for j in read_jobs(q) if j["state"] == "queued" and j["class"] == job["class"]
                    and j["submitted"] < job["submitted"])
        at = clock_text(time.localtime(job["estimated_start"])) if job.get("estimated_start") else "unknown"
        held = f", held: {job['hold']}" if job.get("hold") else ""
        print(f"WAITING: queued, number {job.get('position') or ahead + 1} in class {job['class']}, "
              f"estimated start {at}{held}")
    else:
        print(f"WAITING: running for {int((time.time() - job['started']) / 60)} min")
    print(f"WAITING: zone-tool job wait {job['ticket']}")
