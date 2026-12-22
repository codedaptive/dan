from dan.paths.worktree import job_team


def _matches(previous: dict, job: dict) -> bool:
    return (
        previous.get("ticket") != job.get("ticket")
        and previous.get("kind") == "slot"
        and previous.get("tool") == "ccjin"
        and previous.get("state") in ("done", "broken")
        and previous.get("worktree") == job.get("worktree")
        and previous.get("command") == job.get("command")
        and job_team(previous) == job_team(job)
        and type(previous.get("started")) in (int, float)
        and type(previous.get("finished")) in (int, float)
    )


def overran_last(jobs: list[dict], job: dict, cutoff_min: float) -> bool:
    last = max((previous for previous in jobs if _matches(previous, job)),
               key=lambda previous: previous["finished"], default=None)
    return last is not None and last["finished"] - last["started"] > cutoff_min * 60
