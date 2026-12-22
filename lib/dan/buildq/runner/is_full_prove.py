def is_full_prove(job: dict) -> bool:
    command = job.get("command") or ()
    return (job.get("kind") == "slot" and job.get("tool") == "ccjin"
            and "prove" in command and "--full" in command)
