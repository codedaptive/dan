"""The web deck's one collector: the terminal deck's refresh, run on its own thread for every tab at once."""
import threading
import traceback

from ..model.alert_log import AlertLog
from .log_error import log_error
from ._refresh import _refresh

IDLE_S = 30.0
COLLECT_WAIT_S = 5.0


class Collector:
    """Refresh once per interval while watched. The first request after IDLE_S without a request
    refreshes the shared snapshot even if the thread has not yet gone to sleep."""

    def __init__(self, ports, names, interval, thresholds, collect_mod):
        self.ports = ports
        self.names, self.interval, self.thresholds = names, interval, thresholds
        self.collect_mod, self.clock = collect_mod, ports.clock.now
        self.cache = collect_mod.Cache()
        self.alert_log = AlertLog()
        self.pair = ({}, [])
        self.last_request = self.clock()
        self._stopped = False
        self._wake = threading.Event()
        self._lock = threading.Lock()
        self._collect_lock = threading.Lock()
        self._sleeping = False

    def active(self, now: float) -> bool:
        return now - self.last_request < IDLE_S

    def tick(self, now: float) -> bool:
        """One refresh when active (True); when idle, nothing (False)."""
        with self._lock:
            if not self.active(now):
                self._sleeping = True
                return False
        self._collect()
        return True

    def _collect(self) -> None:
        with self._collect_lock:
            self._refresh_locked()

    def _refresh_locked(self) -> None:
        self.pair = _refresh(self.ports, self.collect_mod, self.names, self.cache, self.thresholds,
                                 self.alert_log, self.pair)

    def latest(self, now: float | None = None, *, timeout: float = COLLECT_WAIT_S) -> tuple:
        """Wait up to timeout seconds for an ongoing refresh, returning the current pair on timeout.
        Otherwise refresh after idle or sleep and return the latest (snapshot, alerts)."""
        refresh = self._request(self.clock() if now is None else now)
        if not self._collect_lock.acquire(timeout=timeout):
            return self.pair
        try:
            if refresh:
                self._refresh_locked()
        finally:
            self._collect_lock.release()
        return self.pair

    def _request(self, now: float) -> bool:
        """Record the request and return whether it followed an idle interval or woke the thread."""
        with self._lock:
            idle = not self.active(now)
            self.last_request = now
            woke = self._sleeping
            if woke:
                self._sleeping = False
                self._wake.set()
            return idle or woke

    def run(self) -> None:
        """Tick until stopped, logging failed ticks. Wait one interval after each active tick or
        after a request wakes the idle thread and takes over that refresh."""
        while not self._stopped:
            try:
                collected = self.tick(self.clock())
            except Exception:
                log_error(self.ports, traceback.format_exc())
                collected = True
            if not collected:
                self._wake.wait()
                self._wake.clear()
            if self._stopped:
                return
            self._wake.wait(self.interval)

    def stop(self) -> None:
        self._stopped = True
        self._wake.set()
