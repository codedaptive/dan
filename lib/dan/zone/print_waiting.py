"""Print where a job that has not ended stands, then the command to wait on it again."""
from datetime import datetime

from dan.timefmt.display import clock_text
from dan.zone.read_jobs import read_jobs


def print_waiting(q, job, *, ports):
    if job["state"] == "queued":
        ahead = sum(1 for j in read_jobs(q, ports=ports) if j["state"] == "queued" and j["class"] == job["class"]
                    and j["submitted"] < job["submitted"])
        at = clock_text(datetime.fromtimestamp(job["estimated_start"]).timetuple()) if job.get("estimated_start") else "unknown"
        held = f", held: {job['hold']}" if job.get("hold") else ""
        print(f"WAITING: queued, number {job.get('position') or ahead + 1} in class {job['class']}, "
              f"estimated start {at}{held}")
        print(f"WAITING: queued, number {job.get('position') or ahead + 1} in class {job['class']}, "
              f"estimated start {at}{held}")
    else:
        print(f"WAITING: running for {int((ports.clock.now() - job['started']) / 60)} min")
    print(f"WAITING: zone-tool job wait {job['ticket']}")
