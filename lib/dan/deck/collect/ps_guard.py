from collections.abc import Callable
from concurrent.futures import Future

from dan.model.errors import ProcessError
from dan.ports.proc import Proc

from ._bounded import _bounded

PS_BACKOFF_S = 60
_Result = tuple[dict | None, ProcessError | OSError | None]


class PsGuard:
    def __init__(self) -> None:
        self._job: Future[_Result] | None = None
        self._started: float | None = None
        self._last_good: dict | None = None
        self._last_result: dict | None = None
        self._backoff: float | None = None
        self._survivor: int | None = None

    def start(self, now: float, proc: Proc, submit: Callable[[], Future[_Result]],
              errors: list[str]) -> Future[_Result] | None:
        if self._job is not None:
            if not self._job.done():
                errors.append("ps: previous run is still running")
                return None
            if not self._take(self._job.result(), now, errors):
                return None
        if self._survivor is not None:
            if proc.pid_alive(self._survivor):
                errors.append(f"ps: backing off, pid {self._survivor} is still alive")
                return None
            self._survivor = None
        if self._backoff is not None and now - self._backoff < PS_BACKOFF_S:
            errors.append("ps: backing off after previous failure")
            return None
        if self._started is not None and now - self._started < 5:
            return None
        self._job = submit()
        self._started = now
        self._backoff = None
        return self._job

    def finish(self, job: Future[_Result] | None, now: float, wait_s: float, errors: list[str]) -> dict | None:
        if job is not None:
            result = _bounded(job, wait_s, "ps", errors)
            if result is None:
                return None
            self._take(result, now, errors)
        if self._job is not None or self._backoff is not None:
            return self._last_good
        return self._last_result

    def _take(self, result: _Result, now: float, errors: list[str]) -> bool:
        self._job = None
        ps, error = result
        self._last_result = ps
        if ps is not None:
            self._last_good = ps
        if isinstance(error, ProcessError) and (error.timeout is not None or error.pid is not None):
            self._backoff = now
            self._survivor = error.pid
        elif ps is not None:
            return True
        errors.append(f"ps: {error}")
        return False
