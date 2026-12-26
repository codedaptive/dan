import json
from collections.abc import Callable
from contextlib import suppress

from dan.failures.append_fault import append_fault
from dan.model.errors import ProcessError
from dan.model.process import Capture
from dan.model.text_without_credentials import text_without_credentials
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.proc import Proc
from dan.scheduler.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION
from dan.scheduler.mirror_job import MirrorJob


def _say_lines(text: str, say: Callable[[str], None] | None) -> None:
    if say:
        for line in filter(None, text.splitlines()):
            say(text_without_credentials(line))


class _Run:
    def __init__(self, proc: Proc, clock: Clock, job: MirrorJob):
        self.proc = proc
        self.clock = clock
        self.job = job
        self.start = clock.monotonic()
        self.deadline = self.start + job.budget_s
        self.killed = False
        self.spent = False

    def child(self, argv: list[str], capture: Capture = "inherit",
              say: Callable[[str], None] | None = None) -> bool:
        left = self.deadline - self.clock.monotonic()
        if self.spent or left <= 0:
            self.spent = True
            return False
        try:
            result = self.proc.run(argv, timeout=min(self.job.child_s, left), stdin=b"", capture=capture)
        except ProcessError as error:
            if error.timeout is not None:
                self.killed = True
                self.spent = left <= self.job.child_s
            _say_lines(error.output.decode("utf-8", "replace"), say)
            return False
        _say_lines(result.text(), say)
        return result.returncode == 0

    def push(self, say: Callable[[str], None]) -> bool:
        git = ["git", "-C", self.job.repo]
        kept = []
        for ref in self.job.refs:
            if self.child([*git, "rev-parse", "-q", "--verify", ref.partition(":")[0]], "discard"):
                kept.append(ref)
            if self.spent:
                return False
        if not kept:
            return False
        push = [*git, "push", "--force", self.job.remote]
        if self.child([*push, *kept], "merged", say):
            return True
        if self.spent or len(kept) == 1:
            return False
        return self.retry(push, kept, say)

    def retry(self, push: list[str], kept: list[str], say: Callable[[str], None]) -> bool:
        say(f"backup: the push of {len(kept)} branches failed; pushing each on its own")
        complete = True
        for ref in kept:
            if not self.child([*push, ref], "merged", say):
                say(f"backup: not pushed: {ref.partition(':')[0]}")
                complete = False
            if self.spent:
                break
        return complete


def mirror_run(proc: Proc, files: Files, clock: Clock, job: MirrorJob, say: Callable[[str], None]) -> bool:
    started = clock.now()
    run = _Run(proc, clock, job)
    complete = run.push(say)
    if job.manifest and not run.spent:
        run.child([job.v1, "sweep-branches", job.manifest], "merged", say)
    finished = clock.monotonic()
    if run.spent or finished >= run.deadline:
        complete = False
        run.spent = True
    if run.killed or run.spent:
        with suppress(OSError):
            append_fault(files, clock, job.fault_log, tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION,
                         reason="mirror-overrun", folder=job.folder, minutes_lost=(finished - run.start) / 60)
    if complete:
        files.write_atomic(job.record, json.dumps({"started": started, "succeeded": clock.now()}))
    return complete
