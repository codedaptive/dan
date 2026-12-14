from __future__ import annotations

from dan.buildq.runner.constants import KILL_AFTER


class RunnerHang:
    """Runner's hang backstop for running run jobs."""

    def enforce_hang(self, job: dict, now: float, cpu: dict[int, float] | None) -> None:
        """Backstop run jobs only: slot output belongs to the caller and cannot prove silence."""
        if job.get("kind") != "run":
            return
        # The watch and stopped use monotonic seconds; submitted/started/finished remain epoch seconds.
        if job.get("stopped") is not None:
            if now - job["stopped"] >= KILL_AFTER:
                self.ports.proc.kill_tree(job["pid"], 9)
            return
        ticket = job["ticket"]
        if ticket not in self.watches:
            window, cpu_pct = self.ports.rules.settings(job.get("env") or {})
            # Give zone-tool's watchdog the first chance to stop the tree and write its HUNG record.
            self.watches[ticket] = self.ports.rules.watch(2 * window, cpu_pct, now)
        watch = self.watches[ticket]
        try:
            size = self.ports.files.info(self.q / f"{ticket}.log").size
        except OSError:
            size = self.log_sizes.get(ticket, 0)
        if size > self.log_sizes.get(ticket, 0):
            watch.output(now)
        self.log_sizes[ticket] = size
        watch.sample(now, cpu)
        if reason := watch.hung(now):
            self.ports.proc.kill_tree(job["pid"], 15)
            self.write(ticket, {"stopped": now, "reason": reason})
