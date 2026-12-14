"""A job's state and how long it has been in it, for its status line."""


def job_detail(j, *, ports):
    if j["state"] == "queued":
        return f"queued {int(ports.clock.now() - j['submitted'])} s"
    if j["state"] == "running":
        return f"running {int(ports.clock.now() - j['started'])} s"
    if j["state"] == "done":
        why = f" ({j['exit_reason']})" if j.get("exit_reason") is not None else ""
        return f"done exit {'-' if j.get('exit') is None else j['exit']}{why}"
    return f"broken: {j.get('reason')}"
