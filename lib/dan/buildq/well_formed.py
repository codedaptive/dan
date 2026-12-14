REQUIRED = ("ticket", "kind", "class", "state", "key", "command", "submitted")


def well_formed(job, name: str) -> bool:
    """Whether a job file has what the runner reads with an index: the common keys, and the ones a start needs. A
    run job needs `env`, `tool` and `record` in every state: its file keeps all three keys. `env` holds the
    submitter's environment while the job is queued or running and is `{}` once it settles (D560). Its `state` and
    `class` are strings: every phase and the shared rules compare and key on them."""
    if not isinstance(job, dict) or any(k not in job for k in REQUIRED):
        return False
    needs = ("tool", "env", "record") if job["kind"] == "run" else ("tool",)
    return (job["ticket"] == name and isinstance(job["command"], list) and isinstance(job["key"], str)
            and isinstance(job["state"], str) and isinstance(job["class"], str)
            and isinstance(job["submitted"], (int, float)) and all(k in job for k in needs))
