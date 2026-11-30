"""CHECK_COULD_NOT_RUN: run_check's ok when the check command exited 5 (it could not run; not a code failure)."""


class _CheckCouldNotRun:
    """Falsy, so a caller testing `ok` never reports a clean check; distinct from False (failed) and None (no gate)."""

    def __bool__(self):
        return False


CHECK_COULD_NOT_RUN = _CheckCouldNotRun()
