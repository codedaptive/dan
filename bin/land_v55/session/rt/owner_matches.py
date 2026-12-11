host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def owner_matches(e) -> bool:
    """True only when the entry's pid is alive and its start time equals its birth.

    The birth is the start time recorded with the pid: by codeteam-rt register, and by
    bin/codeteam's procreg and settle_launching. A failed probe is not a mismatch: proc_start's RuntimeError
    propagates to the caller.
    """
    pid, birth = e.get("pid"), e.get("birth")
    return bool(host.alive(pid) and birth and host.proc_start(pid) == birth)
