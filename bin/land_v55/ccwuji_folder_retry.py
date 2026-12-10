from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A busy refusal runs nothing, so a retry costs one ccwuji start; ccwuji's folder ops (folder make, need, refresh) hold
# folders.lock, and an op holds oplog.lock, for seconds, so 2 s takes either lock soon after it frees without starting
# ccwuji many times a second.
_POLL_SECONDS = 2


def ccwuji_folder_retry(attempt: Callable[[], object], what: str) -> object:
    """attempt's value, calling it again every _POLL_SECONDS while it raises ccwuji's refusal on a held lock: outcome
    "busy" (exit 4) with an answer line naming folders.lock or oplog.lock, the line also naming the holder; for the
    op-log lock ccwuji answers only after its own ~10 s wait (Wuji crates/oplog/src/locks/decide_lock_wait.rs:11).
    Exit 4 also means "ref moved", whose lines name no lock, and that is not retried. So a caller that passed wait
    False still waits out either lock with its own locks released (SPEC v5.5 §11 "A held Wuji lock"). No deadline: the
    wait fails nothing (SPEC-time-limits §3.2), and ccwuji frees the lock when its op ends. The first such refusal
    prints one line to stderr naming `what` and ccwuji's answer lines; any other exception propagates at once."""
    told = False
    while True:
        try:
            return attempt()
        except host.codeteam_jj.JjError as e:
            if not _lock_busy(e):
                raise
            if not told:
                print(f"{what}: waiting for ccwuji's lock: {'; '.join(e.answer['lines'])}", file=host.sys.stderr)
                told = True
        host.time.sleep(_POLL_SECONDS)


def _lock_busy(e: Exception) -> bool:
    answer = e.answer
    if not isinstance(answer, dict) or answer.get("outcome") != "busy":
        return False
    return any("folders.lock" in line or "oplog.lock" in line for line in answer.get("lines", []))
