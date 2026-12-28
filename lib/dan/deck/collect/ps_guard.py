from collections.abc import Callable
from concurrent.futures import Future, wait

from dan.model.errors import ProcessError
from dan.ports.proc import Proc

PS_BACKOFF_S = 60
_Result = tuple[dict | None, Exception | None]


def _outcome(job: Future[_Result]) -> _Result:
    error = job.exception()
    return (None, error) if error is not None else job.result()


class PsGuard:
    def __init__(self) -> None:
        self._job: Future[_Result] | None = None
        self._started: float | None = None
        self._last_good: dict | None = None
        self._last_result: dict | None = None
        self._backoff: float | None = None
        self._survivor: int | None = None
        self._failure: str | None = None

    def _report_standing(self, errors: list[str]) -> None:
        if self._failure is not None:
            errors.append(self._failure)

    def _backing_off(self, now: float, proc: Proc, errors: list[str]) -> bool:
        if self._survivor is not None:
            if proc.pid_alive(self._survivor, started=self._backoff):
                errors.append(f"ps: backing off, pid {self._survivor} is still alive")
                return True
            self._survivor = None
        if self._backoff is not None and now - self._backoff < PS_BACKOFF_S:
            errors.append("ps: backing off after previous failure")
            return True
        return False

    def start(self, now: float, proc: Proc, submit: Callable[[], Future[_Result]],
              errors: list[str]) -> Future[_Result] | None:
        if self._job is not None:
            if not self._job.done():
                errors.append("ps: previous run is still running")
                self._report_standing(errors)
                return None
            if not self._take(_outcome(self._job), now, errors):
                return None
        if self._backing_off(now, proc, errors):
            return None
        if self._started is not None and now - self._started < 5:
            self._report_standing(errors)
            return None
        self._job = submit()
        self._started = now
        self._backoff = None
        return self._job

    def finish(self, job: Future[_Result] | None, now: float, wait_s: float, errors: list[str]) -> dict | None:
        if job is not None:
            if wait([job], timeout=wait_s).done:
                self._take(_outcome(job), now, errors)
            else:
                errors.append(f"ps: no answer in {wait_s} s")
                errors.append("ps: previous run is still running")
                self._report_standing(errors)
        if self._job is not None or self._backoff is not None:
            return self._last_good
        return self._last_result

    def _take(self, result: _Result, now: float, errors: list[str]) -> bool:
        self._job = None
        self._failure = None
        ps, error = result
        self._last_result = ps
        if ps is not None:
            self._last_good = ps
            return True
        message = f"ps: {error}"
        errors.append(message)
        if isinstance(error, ProcessError) and (error.timeout is not None or error.pid is not None):
            self._backoff = now
            self._survivor = error.pid
        else:
            self._failure = message
        return False
