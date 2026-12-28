from __future__ import annotations

from dan.buildq.runner.constants import KILL_AFTER
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.say import say
from dan.buildq.runner.slot_verdict import slot_verdict
from dan.model.errors import ProcessError
from dan.model.exit_fields import exit_fields


class RunnerHang:
    """Runner's hang backstop for run jobs and deadlines for slot jobs."""

    def _silent_seconds(self, job: dict, now: float) -> float:
        if job["tool"] == "xcodebuild":
            return 0
        try:
            output = self.ports.files.info(self.q / f"{job['ticket']}.log").mtime_ns / 1_000_000_000
        except OSError:
            return now - job["started"]
        return now - max(job["started"], output)

    def _try_kill_tree(self, pid: int, sig: int) -> None:
        try:
            self.ports.proc.kill_tree(pid, sig)
        except ProcessError as error:
            say(f"buildq: runner kill_tree: pid {pid}: {' '.join(str(error).split())}")

    def enforce_slot_deadline(self, job: dict, now: float) -> None:
        ticket = job["ticket"]
        try:
            kids = self.ports.proc.descendants(job["pid"])
        except ProcessError as error:
            say(f"buildq: runner descendants: pid {job['pid']}: {' '.join(str(error).split())}")
            return
        limits = self.slot_limits
        g7 = job.get("class") in ("land", "full") or "--full" in job.get("command", [])
        wall = limits.g7_wall_s if g7 else limits.wall_s
        verdict = slot_verdict(len(kids) > 1, self._silent_seconds(job, now),
                               now - job.get("first_started", job["started"]), limits.silence_s, wall)
        if verdict == "fault":
            if ticket not in self.slot_faults:
                say(f"buildq: tool fault silent-live-child: job {ticket} ({job['tool']}) printed nothing for "
                    f"{limits.silence_s / 60:g} min with a live child; left running")
                self.slot_faults.add(ticket)
            return
        if verdict == "keep":
            self.slot_faults.discard(ticket)
            return
        if self._stop_slot(job, verdict, wall) is not None:
            self.slot_faults.discard(ticket)
            for kid in kids:
                self._try_kill_tree(kid, 9)

    def _stop_slot(self, job: dict, verdict: str, wall: float) -> dict | None:
        if verdict == "end":
            reason = f"tool fault wall-time: ran past its wall time of {wall / 60:g} min"
            return self.settle(job, "broken", expect="running", reason=reason, fault="wall-time",
                               **exit_fields(-9, reason))
        written = self.write(job["ticket"], {
            "state": "queued", "front": True, "started": None, "position": None, "hold": None, "guarantee": None,
            "first_started": job.get("first_started", job["started"]),
            "requeued": (job.get("requeued") or 0) + 1,
            "reason": f"reaped: no child process and no output for {self.slot_limits.silence_s / 60:g} min",
        }, expect="running")
        if written is not None:
            runner_log(self.ports, self.q, f"requeue {job['ticket']} reaped silent slot count {written['requeued']}")
        return written

    def watch_hang(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        cpu = self.ports.rules.tree_cpu(job["pid"], table, exclude=(self.ports.pid,),
                                        sample=self.ports.proc.cpu_seconds)
        self.enforce_hang(job, self.ports.clock.monotonic(), cpu)

    def enforce_hang(self, job: dict, now: float, cpu: dict[int, float] | None) -> None:
        if job.get("kind") != "run":
            return
        ticket = job["ticket"]
        stopped = self.stops.get(ticket) if job.get("stopped") is None else job["stopped"]
        if stopped is not None:
            if now - stopped >= KILL_AFTER:
                self._try_kill_tree(job["pid"], 9)
            return
        if reason := self._hang_reason(job, now, cpu):
            self._try_kill_tree(job["pid"], 15)
            written = self.write(ticket, {"stopped": now, "reason": reason}, expect="running")
            if written is None and self.has_child(ticket):
                self.stops[ticket] = now

    def _hang_reason(self, job: dict, now: float, cpu: dict[int, float] | None) -> str | None:
        ticket = job["ticket"]
        if ticket not in self.watches:
            window, cpu_pct = self.hang_settings.get(ticket) or self.ports.rules.settings(job.get("env") or {})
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
        return watch.hung(now)
