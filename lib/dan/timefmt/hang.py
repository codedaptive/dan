"""Hang decisions from output times and process CPU samples."""
from __future__ import annotations
import math
from collections import deque
from collections.abc import Mapping


WINDOW_ENV = "CODETEAM_HANG_WINDOW"
CPU_ENV = "CODETEAM_HANG_CPU_PCT"


def settings(env: Mapping[str, str]) -> tuple[float, float]:
    values = []
    for name, default in ((WINDOW_ENV, 600.0), (CPU_ENV, 1.0)):
        try:
            value = float(env.get(name, default))
        except ValueError:
            value = default
        values.append(value if math.isfinite(value) and value > 0 else default)
    return values[0], values[1]


class HangWatch:
    def __init__(self, window: float, cpu_pct: float, start: float, watch_output: bool = True):
        self.window = window
        self.cpu_pct = cpu_pct
        self.start = start
        self.watch_output = watch_output
        self.last_output = start
        self.previous: dict[int, float] = {}
        self.samples: deque[tuple[float, float | None]] = deque()

    def output(self, t: float) -> None:
        self.last_output = max(self.last_output, t)

    def sample(self, t: float, cpu_by_pid: Mapping[int, float] | None) -> None:
        delta = None
        if cpu_by_pid is not None:
            delta = sum(max(0, cpu - self.previous.get(pid, 0)) for pid, cpu in cpu_by_pid.items())
            self.previous = dict(cpu_by_pid)
        self.samples.append((t, delta))
        while self.samples and self.samples[0][0] <= t - self.window:
            self.samples.popleft()

    def hung(self, t: float) -> str | None:
        if t - self.start < self.window:
            return None
        silent = t - self.last_output
        if self.watch_output and silent < self.window:
            return None
        while self.samples and self.samples[0][0] <= t - self.window:
            self.samples.popleft()
        if not self.samples:
            return None
        used = 0.0
        for _, cpu in self.samples:
            if cpu is None:
                return None
            used += cpu
        threshold = self.window * self.cpu_pct / 100
        if used >= threshold:
            return None
        return (f"hung: silent for {silent:.1f} s; tree CPU {used:.3f} s over {self.window:g} s "
                f"is below {threshold:.3f} s ({self.cpu_pct:g}%)")
