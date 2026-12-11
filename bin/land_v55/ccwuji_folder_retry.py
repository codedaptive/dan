from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A held-lock refusal runs nothing, so a retry costs one ccwuji start; ccwuji holds each of its locks (the folders lock
# for its folder ops, the op-log lock for an op, a join lock for a join) for seconds, so 2 s takes a lock soon after
# it frees without starting ccwuji many times a second.
_POLL_SECONDS = 2


def ccwuji_folder_retry(attempt: Callable[[], object], what: str) -> object:
    """attempt's value, calling it again every _POLL_SECONDS while it raises a ccwuji refusal naming any held Wuji lock
    (a line with ".lock is held by", shared's codeteam_jj._lock_held): such a refusal ran nothing, so it is tried
    again (SPEC v5.5 §11 "A held Wuji lock"). ccwuji refuses a held folders lock at once (outcome "busy", exit 4) and a
    held op-log lock after its own ~10 s wait (outcome "failed", exit 5, or "busy", exit 4, as ccwuji 0.9.3 and 0.9.4
    have answered); the outcome does not matter, only the line, which also names the holder. Any other refusal is
    raised at once: exit 4 "ref moved", which names no lock, or a failed answer with no held-lock line. So a caller
    that passed wait False still waits out a held lock with its own locks released. No deadline: the wait fails
    nothing (SPEC-time-limits §3.2), and ccwuji frees the lock when its op ends. The first such refusal prints one
    line to stderr naming `what` and ccwuji's answer lines; any other exception propagates at once."""
    told = False
    while True:
        try:
            return attempt()
        except host.codeteam_jj.JjError as e:
            # answer is None when ccwuji's answer was not JSON, and _lock_held reads it as a dict.
            if not isinstance(e.answer, dict) or not host.codeteam_jj._lock_held(e.answer):
                raise
            if not told:
                print(f"{what}: waiting for ccwuji's lock: {'; '.join(e.answer['lines'])}", file=host.sys.stderr)
                told = True
        host.time.sleep(_POLL_SECONDS)
