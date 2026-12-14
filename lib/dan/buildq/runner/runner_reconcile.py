from __future__ import annotations

import math
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.log_answered import log_answered
from dan.buildq.pid_started import pid_started
from dan.buildq.process_table import process_table
from dan.buildq.ps_command import ps_command
from dan.buildq.read_json import read_json
from dan.buildq.runner.ccjin_run import ccjin_run
from dan.buildq.runner.record_mtime import record_mtime
from dan.buildq.runner.runner_settle_over import RunnerSettleOver
from dan.model.exit_fields import ADOPTED, CCJIN_NO_VERDICT, NO_FRESH_RECORD, RUNNER_STOPPED, exit_fields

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
        """Moves a job out of queued or running; its job file's env is emptied (D560). A caller that passes no `exit`
        settles a job whose process never ran: exit "unknown", with the reason that the job never started. With
        `expect`, the job file is changed only while its state on disk is still `expect`. The written job, or None
        when nothing was written."""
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
            # An empty table preserves a failed listing as unknown without retrying ps for each job.
            table = process_table(self.ports.proc)
        for job in list(self.jobs.values()):
            self.guarded(job, lambda j: self.reconcile_job(j, table))

    def reconcile_job(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        state, slot = job.get("state"), job.get("kind") == "slot"
        if state == "queued" and slot and not self.ports.proc.pid_alive(job.get("pid"), started=pid_started(job)):
            self.settle(job, "broken", reason="submitter gone before start")
        elif state == "running" and slot:
            self.reconcile_slot(job)
        elif state == "running":
            self.reconcile_run(job, table)

    def reconcile_run(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        """A running run job: one with no pid is given its child's (child_pid); one whose process is over settles
        (finish_run), and its child is forgotten only once that settle returns, so a settle that raises keeps the
        child's exit for the next decision and for RunnerJobRaise; a live one is watched for a hang."""
        if job.get("pid") is None and (job := self.child_pid(job)) is None:
            return
        over, rc = self.ended(job)
        if over:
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
        """A run job's process is over (rc is its exit code when the runner started it, None when it adopted it).
        Every settle it makes passes `expect` on to settle. Done needs a record this run wrote: one newer than
        `record_mtime`, whose result and exit are the job's and which the history learns from only once the
        settle has written, so a settle that raises or writes nothing leaves no history line. A process that left no
        fresh record is broken with `gone_reason`, whatever its exit code. The exceptions are a ccjin job (last
        sentence) and a job `zone-test` answered from an existing record (it is older, or restamped): done with that
        record's result, flagged
        `answered`, and no history line, since nothing ran. A job stopped by the hang backstop is broken with its hung
        reason, even if a record exists. A broken job keeps its process's exit; a done job takes the record's exit,
        or its process's when the record has none. A process killed by a signal records minus the signal number and
        `killed by <SIGNAME>`; an adopted job whose exit nothing recorded, exit "unknown" with the reason why. A ccjin
        job (ccjin_run) that the hang backstop did not stop settles by its process's exit, with no record read and no
        history line: exit 0 is done PASS, exit 1 done FAIL, and any other exit, a signal or an adopted job is broken,
        since ccjin gave no verdict."""
        ran = exit_fields(rc, ADOPTED)
        if job.get("stopped") is not None:
            return self.settle(job, "broken", expect, reason=job["reason"], **ran)
        if ccjin_run(self.ports, job):
            if rc in (0, 1):
                return self.settle(job, "done", expect, result=("PASS", "FAIL")[rc], **ran)
            return self.settle(job, "broken", expect, reason=CCJIN_NO_VERDICT, **ran)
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
        """A slot job settles itself when its tool ends. When its codeteam-slot process is gone (a pid that now names
        a process started after the job's submit counts as gone), or its pid no longer runs the tool, the runner
        settles it done with exit "unknown", but only while the job file still says running: a slot that recorded its
        own exit keeps it, and the snapshot takes what is on disk."""
        pid = job.get("pid")
        if self.ports.proc.pid_alive(pid, started=pid_started(job)) and job["tool"] in ps_command(self.ports.proc, pid):
            return
        self.settle(job, "done", expect="running", **exit_fields(None, SLOT_GONE))
