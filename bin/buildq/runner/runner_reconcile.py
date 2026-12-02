from __future__ import annotations

import math
import os
from pathlib import Path
import time

import codeteam_hang
from codeteam_pid_alive import pid_alive

from buildq.exit_fields import exit_fields
from buildq.runner.ccjin_run import ccjin_run
from buildq.runner.config import Config
from buildq.runner.constants import ANSWERED, LINE_BYTES, SINGLE_WAIT
from buildq.runner.ps_command import ps_command
from buildq.runner.read_json import read_json
from buildq.runner.record_mtime import record_mtime

NEVER_STARTED = "the job never started"
ADOPTED = "the runner adopted the job after a restart and could not collect its exit"
CCJIN_NO_VERDICT = ("ccjin gave no pass or fail verdict (exit 2: a check-file or lane problem; 5: refused before any "
                    "run)")
SLOT_GONE = ("the codeteam-slot process ended without recording the tool's exit (killed by SIGKILL, or its pid was "
             "reused)")


class RunnerReconcile:
    """Runner's prune and reconcile: old settled jobs go, running jobs whose process is over settle."""

    def prune(self, cfg: Config) -> None:
        cutoff = time.time() - cfg.retention_hours * 3600
        for job in list(self.jobs.values()):
            if job.get("state") in ("done", "broken") and (job.get("finished") or math.inf) < cutoff:
                for ext in ("json", "log"):
                    (self.q / f"{job['ticket']}.{ext}").unlink(missing_ok=True)
                del self.jobs[job["ticket"]]

    def settle(self, job: dict, state: str, expect: str | None = None, **fields) -> None:
        """Moves a job out of queued or running; its job file's env is emptied (D560). A caller that passes no `exit`
        settles a job whose process never ran: exit "unknown", with the reason that the job never started. With
        `expect`, the job file is changed only while its state on disk is still `expect`."""
        if "exit" not in fields:
            fields = {**exit_fields(None, NEVER_STARTED), **fields}
        self.write(job["ticket"], {"state": state, "finished": time.time(), "position": None, "hold": None, **fields},
                   expect=expect)
        self.watches.pop(job["ticket"], None)
        self.log_sizes.pop(job["ticket"], None)

    def reconcile(self) -> None:
        table = {}
        if any(j.get("state") == "running" and j.get("kind") == "run" for j in self.jobs.values()):
            # An empty table preserves a failed listing as unknown without retrying ps for each job.
            table = codeteam_hang._process_table() or {}
        for job in list(self.jobs.values()):
            state, slot = job.get("state"), job.get("kind") == "slot"
            if state == "queued" and slot and not pid_alive(job.get("pid")):
                self.settle(job, "broken", reason="submitter gone before start")
            elif state == "running" and slot:
                self.reconcile_slot(job)
            elif state == "running":
                self.reconcile_run(job, table)

    def reconcile_run(self, job: dict, table: dict[int, tuple[int, float]]) -> None:
        pid, child = job.get("pid"), self.children.get(job["ticket"])
        if pid is None:
            return self.settle(job, "broken", reason="the runner stopped before it started this job")
        if child is not None:
            rc = child.poll()
            if rc is not None:
                del self.children[job["ticket"]]
                return self.finish_run(job, rc)
        elif not pid_alive(pid):
            return self.finish_run(job, None)
        self.enforce_hang(job, time.monotonic(), codeteam_hang.tree_cpu(pid, table, exclude=(os.getpid(),)))

    def answered(self, job: dict) -> bool:
        """Whether `zone-test` answered this job from an existing record instead of running. The job's log says so in
        its first non-wait line after any leading --single wait lines; nothing later counts."""
        try:
            with open(self.q / f"{job['ticket']}.log", errors="replace") as log:
                line = log.readline(LINE_BYTES)
                while line.rstrip("\n") == SINGLE_WAIT:
                    line = log.readline(LINE_BYTES)
        except OSError:
            return False
        return ANSWERED.match(line) is not None

    def finish_run(self, job: dict, rc: int | None) -> None:
        """A run job's process is over (rc is its exit code when the runner started it, None when it adopted it).
        Done needs a record this run wrote: one newer than `record_mtime`, whose result and exit are the job's and
        which the history learns from. A process that left no fresh record is broken, whatever its exit code. The
        exceptions are a ccjin job (last sentence) and a job `zone-test` answered from an existing record (it is older,
        or restamped): done with that record's result, flagged `answered`, and no history line, since nothing ran. A
        job stopped by the hang backstop is broken with its hung reason, even if a record exists. A broken job keeps
        its process's exit; a done job takes the record's exit, or its process's when the record has none. A process
        killed by a signal records minus the signal number and `killed by <SIGNAME>`; an adopted job whose exit nothing
        recorded, exit "unknown" with the reason why. A ccjin job (ccjin_run) settles by its process's exit, with no
        record read and no history line: exit 0 is done PASS, exit 1 done FAIL, and any other exit, a signal or an
        adopted job is broken, since ccjin gave no verdict."""
        ran = exit_fields(rc, ADOPTED)
        if job.get("stopped") is not None:
            return self.settle(job, "broken", reason=job["reason"], **ran)
        if ccjin_run(job):
            if rc in (0, 1):
                return self.settle(job, "done", result=("PASS", "FAIL")[rc], **ran)
            return self.settle(job, "broken", reason=CCJIN_NO_VERDICT, **ran)
        record = read_json(Path(job["record"])) if job.get("record") else None
        recorded = isinstance(record, dict) and record.get("exit") is not None
        ended = exit_fields(record["exit"], ADOPTED) if recorded else ran
        if isinstance(record, dict) and record.get("result") in ("PASS", "FAIL") and self.answered(job):
            return self.settle(job, "done", result=record["result"], answered=True, **ended)
        mtime = record_mtime(job.get("record"))
        if not isinstance(record, dict) or mtime is None or mtime <= (job.get("record_mtime") or -math.inf):
            return self.settle(job, "broken", reason="process gone without a fresh record", **ran)
        self.history.append(job, record, time.time())
        self.settle(job, "done", result=record.get("result"), **ended)

    def reconcile_slot(self, job: dict) -> None:
        """A slot job settles itself when its tool ends. When its codeteam-slot process is gone, or its pid no longer
        runs the tool, the runner settles it done with exit "unknown", but only while the job file still says running:
        a slot that recorded its own exit keeps it, and the snapshot takes what is on disk."""
        pid = job.get("pid")
        if pid_alive(pid) and job["tool"] in ps_command(pid):
            return
        self.settle(job, "done", expect="running", **exit_fields(None, SLOT_GONE))
