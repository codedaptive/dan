from __future__ import annotations

from buildq.runner.constants import ANSWERED, LINE_BYTES, SINGLE_WAIT


class RunnerAnswered:
    """Runner's reading of whether a run job was answered from an existing record (RunnerReconcile.finish_run)."""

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
