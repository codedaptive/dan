from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.log_answered import log_answered
from dan.buildq.pid_started import pid_started
from dan.buildq.process_table import process_table
from dan.buildq.ps_command import ps_command
from dan.buildq.read_json import read_json
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.runner.jin_rerun import jin_rerun
from dan.buildq.runner.proof import proof_fields
from dan.buildq.runner.record_mtime import record_mtime
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.runner_settle_over import RunnerSettleOver
from dan.model.exit_fields import ADOPTED, NO_FRESH_RECORD, RUNNER_STOPPED, exit_fields

if TYPE_CHECKING:
    from dan.model.queue import Config

NEVER_STARTED = "the job never started"
SLOT_GONE = ("the codeteam-slot process ended without recording the tool's exit (killed by SIGKILL, or its pid was "
             "reused)")


class RunnerReconcile(RunnerSettleOver):
    """Runner's prune and reconcile: old settled jobs go, running jobs whose process is over settle."""

    def prune(self, cfg: Config) -> None:
        cutoff = self.ports.clock.now() - cfg.retention_hours * 3600
        for job in list(self.jobs.values()):
            self.guarded(job, lambda j: self.prune_job(j, cutoff))

    def prune_job(self, job: dict, cutoff: float) -> None:
        if job.get("state") in ("done", "broken") and (job.get("finished") or math.inf) < cutoff:
            for ext in ("json", "log"):
                self.ports.files.remove(self.q / f"{job['ticket']}.{ext}", missing_ok=True)
            del self.jobs[job["ticket"]]

    def settle(self, job: dict, state: str, expect: str | None = None, **fields) -> dict | None:
        """Settle under the expected state, recording an unknown exit for a job that never ran."""
        if "exit" not in fields:
            fields = {**exit_fields(None, NEVER_STARTED), **fields}
        written = self.write(job["ticket"], {"state": state, "finished": self.ports.clock.now(), "position": None, "hold": None,
                                             **fields}, expect=expect)
        self.watches.pop(job["ticket"], None)
        self.log_sizes.pop(job["ticket"], None)
        return written

    def reconcile(self) -> None:
        table = {}
        if any(j.get("state") == "running" and j.get("kind") == "run" for j in self.jobs.values()):
            table = process_table(self.ports.proc)
        for job in list(self.jobs.values()):
            self.guarded(job, lambda j: self.reconcile_job(j, table))
        self.slot_faults.intersection_update(ticket for ticket, job in self.jobs.items() if job.get("state") == "running")

    def reconcile_job(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        state, kind = job.get("state"), job.get("kind")
        if state == "queued":
            if kind == "slot":
                pid, stamp = job.get("pid"), pid_started(job)
            elif kind == "run" and job.get("submitter") is not None:
                pid, stamp = job["submitter"], job.get("submitted")
            else:
                return
            if not self.ports.proc.pid_alive(pid, started=stamp):
                self.settle(job, "broken", reason="submitter gone before start")
        elif state == "running" and kind == "slot":
            self.reconcile_slot(job)
        elif state == "running":
            self.reconcile_run(job, table)

    def reconcile_run(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        """Watch a live child or repeat, requeue or settle an ended run before forgetting its exit."""
        if job.get("pid") is None and (job := self.child_pid(job)) is None:
            return
        over, rc = self.ended(job)
        if over:
            if rc in (4, 5) and job.get("stopped") is None and job_jin(self.ports, job):
                n = (job.get("repeats") or 0) + 1
                step = jin_rerun(rc, n - 1)
                runner_log(self.ports, self.q, f"{step} {job['ticket']} exit {rc} after {n - 1} reruns")
                if step == "repeat":
                    self.write(job["ticket"], {"repeats": n}, expect="running")
                    self.start_child(job | {"jin2": True, "repeats": n}, repeat=True)
                    return
                if step == "requeue":
                    self.write(job["ticket"], {"state": "queued", "front": True, "pid": None, "started": None,
                                               "position": None, "hold": None, "record_mtime": None,
                                               "guarantee": None, "submitter": None, "repeats": n}, expect="running")
                else:
                    self.finish_run(job, rc)
            else:
                if job["ticket"] not in self.children:
                    runner_log(self.ports, self.q, f"adopt {job['ticket']}: no exit to collect, settled once")
                self.finish_run(job, rc)
            self.forget_child(job["ticket"])
            return
        cpu = self.ports.rules.tree_cpu(job["pid"], table, exclude=(self.ports.pid,),
                                        sample=self.ports.proc.cpu_seconds)
        self.enforce_hang(job, self.ports.clock.monotonic(), cpu)

    def child_pid(self, job: dict) -> dict | None:
        """A running job whose file has no pid: when the runner has its child (the pid write after the spawn did not
        land), the child's pid is written with `started` stamped now, as start() does, and the written job returned;
        with no child the runner stopped before it started the job, which settles broken. None when there is nothing
        more to reconcile."""
        if (child := self.children.get(job["ticket"])) is None:
            self.settle(job, "broken", reason=RUNNER_STOPPED)
            return None
        return self.write(job["ticket"], {"pid": child, "started": self.ports.clock.now()}, expect="running")

    def forget_child(self, ticket: str) -> None:
        self.children.pop(ticket, None)
        self.exits.pop(ticket, None)

    def ended(self, job: dict) -> tuple[bool, int | None]:
        """Whether a running job's process is over, and its exit code when it was the runner's own child: a child is
        over once it has exited; with no child, the job is over when its pid is None or not alive, or now names a
        process started after the job's pid_started (a reused pid)."""
        # A reaped pid can be reused while a stalled settlement still needs its exit.
        ticket = job["ticket"]
        if (child := self.children.get(ticket)) is not None:
            if ticket not in self.exits:
                rc = self.ports.proc.wait(child, timeout=0)
                if rc is None:
                    return False, None
                self.exits[ticket] = rc
            return True, self.exits[ticket]
        return job.get("pid") is None or not self.ports.proc.pid_alive(job["pid"], started=pid_started(job)), None

    def finish_run(self, job: dict, rc: int | None, gone_reason: str = NO_FRESH_RECORD,
                   expect: str | None = None) -> dict | None:
        ran = exit_fields(rc, ADOPTED)
        if job.get("stopped") is not None:
            return self.settle(job, "broken", expect, reason=job["reason"], **ran)
        if job_jin(self.ports, job):
            fields = proof_fields(self.ports.files, self.q / f"{job['ticket']}.log", job, ran["exit"])
            return self.settle(job, expect=expect, **fields, **ran)
        record = read_json(self.ports.files, Path(job["record"])) if job.get("record") else None
        recorded = isinstance(record, dict) and record.get("exit") is not None
        ended = exit_fields(record["exit"], ADOPTED) if recorded else ran
        if (isinstance(record, dict) and record.get("result") in ("PASS", "FAIL")
                and log_answered(self.ports.files, self.q / f"{job['ticket']}.log", crlf=True)):
            return self.settle(job, "done", expect, result=record["result"], answered=True, **ended)
        mtime = record_mtime(self.ports.files, job.get("record"))
        if not isinstance(record, dict) or mtime is None or mtime <= (job.get("record_mtime") or -math.inf):
            return self.settle(job, "broken", expect, reason=gone_reason, **ran)
        if (written := self.settle(job, "done", expect, result=record.get("result"), **ended)) is not None:
            self.history.append(job, record, self.ports.clock.now())  # only once the settle wrote: no line for a skipped write
        return written

    def reconcile_slot(self, job: dict) -> None:
        """When the submitter vanishes, preserve any exit the slot already recorded on disk."""
        pid = job.get("pid")
        if self.ports.proc.pid_alive(pid, started=pid_started(job)) and job["tool"] in ps_command(self.ports.proc, pid):
            self.enforce_slot_deadline(job, self.ports.clock.now())
            return
        self.settle(job, "done", expect="running", **exit_fields(None, SLOT_GONE))
