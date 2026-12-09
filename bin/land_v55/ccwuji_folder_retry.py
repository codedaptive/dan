from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A busy refusal runs nothing, so a retry costs one ccwuji start; ccwuji's folder ops (folder make, need, refresh) hold
# folders.lock for seconds, so 2 s takes the lock soon after it frees without starting ccwuji many times a second.
_POLL_SECONDS = 2


def ccwuji_folder_retry(attempt: Callable[[], object], what: str) -> object:
    """attempt's value, calling it again every _POLL_SECONDS while it raises ccwuji's busy refusal for its folders lock
    (outcome "busy" with an answer line naming folders.lock; exit 4 also means "ref moved", which is not retried). No
    deadline: the wait fails nothing (SPEC-time-limits §3.2), and ccwuji frees the lock when its op ends. The first busy
    refusal prints one line to stderr naming `what` and the holder; any other exception propagates at once."""
    told = False
    while True:
        try:
            return attempt()
        except host.codeteam_jj.JjError as e:
            if not _folders_busy(e):
                raise
            if not told:
                print(f"{what}: waiting for ccwuji's folders lock: {'; '.join(e.answer['lines'])}",
                      file=host.sys.stderr)
                told = True
        host.time.sleep(_POLL_SECONDS)


def _folders_busy(e: Exception) -> bool:
    answer = e.answer
    return (isinstance(answer, dict) and answer.get("outcome") == "busy"
            and any("folders.lock" in line for line in answer.get("lines", [])))
