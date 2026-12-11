"""HangWatch: the hang decision over output times and CPU samples, for codeteam_hang.HangWatch."""

from __future__ import annotations

host: object  # a live view of share/codeteam_hang.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_hang's behalf


class HangWatch:
    def __init__(self, window: float, cpu_pct: float, start: float, watch_output: bool = True):
        self.window = window
        self.cpu_pct = cpu_pct
        self.start = start
        self.watch_output = watch_output
        self.last_output = start
        self.previous: dict[int, float] = {}
        self.samples: host.deque[tuple[float, float | None]] = host.deque()

    def output(self, t: float) -> None:
        self.last_output = max(self.last_output, t)

    def sample(self, t: float, cpu_by_pid: host.Mapping[int, float] | None) -> None:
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
