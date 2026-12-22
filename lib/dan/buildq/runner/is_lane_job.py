from dan.buildq.runner.is_full_prove import is_full_prove


def is_lane_job(job: dict) -> bool:
    return (job.get("kind") == "slot" and job.get("tool") == "ccjin"
            and "prove" in (job.get("command") or ()) and not is_full_prove(job))
