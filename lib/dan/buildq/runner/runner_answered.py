from __future__ import annotations

from dan.buildq.runner.constants import ANSWERED, LINE_BYTES, SINGLE_WAIT


class RunnerAnswered:
    """Runner's reading of whether a run job was answered from an existing record (RunnerReconcile.finish_run)."""

    def answered(self, job: dict) -> bool:
        """Whether `zone-test` answered this job from an existing record instead of running. The job's log says so in
        its first non-wait line after any leading --single wait lines; nothing later counts."""
        try:
            path = self.q / f"{job['ticket']}.log"
            offset = 0
            while True:
                data = self.ports.files.read_bytes(path, offset=offset, limit=LINE_BYTES)
                line, sep, _ = data.partition(b"\n")
                if line.rstrip(b"\r").decode(errors="replace") != SINGLE_WAIT or not sep:
                    return ANSWERED.match(line.decode(errors="replace")) is not None
                offset += len(line) + 1
        except OSError:
            return False
