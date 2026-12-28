from collections.abc import Callable
from concurrent.futures import Future
from threading import Thread

_Tree = dict[int, float] | None
_Sample = Callable[[], _Tree]


def _start(sample: _Sample) -> Future[_Tree]:
    future: Future[_Tree] = Future()

    def run() -> None:
        try:
            future.set_result(sample())
        except BaseException as error:
            future.set_exception(error)

    Thread(target=run, daemon=True).start()
    return future


class HangTreeSample:
    def __init__(self, sample: _Sample, wait: float,
                 start: Callable[[_Sample], Future[_Tree]] = _start) -> None:
        self._sample = sample
        self._wait = wait
        self._start = start
        self._in_flight: Future[_Tree] | None = None

    def __call__(self) -> _Tree:
        if self._in_flight is not None and not self._in_flight.done():
            return None
        self._in_flight = None
        future = self._start(self._sample)
        try:
            return future.result(timeout=self._wait)
        except TimeoutError as error:
            if future.done() and future.exception() is error:
                raise
            self._in_flight = future
            return None
