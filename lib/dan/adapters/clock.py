"""The system clock."""
import time
from contextlib import contextmanager

from dan.model.clock import duration


class SystemClock:
    def new_sid(self) -> str:
        import uuid
        return str(uuid.uuid4())

    def now(self) -> float:
        return time.time()

    def now_ns(self) -> int:
        return time.time_ns()

    def monotonic(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(duration(seconds))

    @contextmanager
    def periodic(self, seconds, action):
        import threading
        interval = duration(seconds)
        stop = threading.Event()

        def repeat():
            while True:
                action()
                if stop.wait(interval):
                    return

        timer = threading.Thread(target=repeat, daemon=True)
        timer.start()
        try:
            yield
        finally:
            stop.set()
            timer.join()
