def fault_folder(ports, job: dict | None) -> str:
    """The folder a job's fault line names: the job's worktree, else the caller's own folder."""
    return (job or {}).get("worktree") or str(ports.cwd)
