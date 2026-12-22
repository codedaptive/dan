from dan.buildq.runner.is_lane_job import is_lane_job
from dan.paths.worktree import job_team


def lane_hold(job: dict, jobs: list[dict]) -> tuple[str, str | None, str | None]:
    team = job_team(job)
    behind = next((j["ticket"] for j in jobs if j.get("state") == "running" and j.get("lane") == "team"
                   and is_lane_job(j) and job_team(j) == team), None)
    return "lane", behind, job.get("lane_reason")
