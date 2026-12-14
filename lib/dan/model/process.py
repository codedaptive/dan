"""Process data, independent of the host's process handles and stream objects."""
from dataclasses import dataclass
from typing import Literal

Capture = Literal["both", "merged", "stdout", "inherit", "discard", "stderr"]


@dataclass(frozen=True)
class Result:
    returncode: int
    stdout: bytes = b""
    stderr: bytes = b""

    def text(self) -> str:
        from dan.model.files import record_text
        return record_text(self.stdout, "replace")

    def error_text(self) -> str:
        from dan.model.files import record_text
        return record_text(self.stderr, "replace")
