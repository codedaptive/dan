from pathlib import Path

from dan.paths.program_name import program_name

SLOT = program_name("codeteam-slot")


class AlwaysRefused(Exception):
    """codeteam-slot --always would not run its command: code 2 for a refused or bad call, 7 for a queue fault, 4
    for a deadline that passed before the ticket came. The message is one line, the program's name and the reason.
    job_file is the job written before the refusal, and record the --record FILE already parsed, when there are."""

    def __init__(self, code: int, reason: str, *, job_file: Path | None = None, record: str | None = None) -> None:
        self.code = code
        self.reason = reason
        self.job_file = job_file
        self.record = record
        super().__init__(reason)

    def __str__(self) -> str:
        return " ".join(f"{SLOT}: {self.reason}".splitlines())
