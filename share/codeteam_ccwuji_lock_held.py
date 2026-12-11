"""codeteam_ccwuji_lock_held: the held-lock line of a ccwuji refusal, for codeteam_jj._lock_held."""


def _lock_held(answer) -> str | None:
    # The refusal's held-lock line, or None. On ccwuji 0.9.1, and on 0.9.3 with WUJI_FOLDERS_WAIT_SECS=0
    # (codeteam_ccwuji's wait False), folders.lock answers outcome "busy", exit 4,
    # "the lock <path>/<name>.lock is held by pid N ...; nothing ran", at once; oplog.lock answers outcome
    # "failed", exit 5, "the op log's lock: <path>/oplog.lock is held by pid N ...", after ccwuji's own ~10 s wait.
    # On 0.9.3 after-publish reports a held join-<zone>.lock as outcome "zone-held", exit 3, in `held`, with the line
    # "zone <z> not moved: join-<z> is held by ...", which this does not match.
    if answer.get("ok") is True:
        return None
    return next((line for line in answer.get("lines", ()) if ".lock is held by" in line), None)
