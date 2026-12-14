"""Process data, independent of the host's process handles and stream objects."""
from dataclasses import dataclass
from typing import Literal

from dan.model.files import record_text

Capture = Literal["both", "merged", "stdout", "inherit", "discard"]


@dataclass(frozen=True)
class Result:
    returncode: int
    stdout: bytes = b""
    stderr: bytes = b""

    def text(self) -> str:
        return record_text(self.stdout, "replace")

    def error_text(self) -> str:
        return record_text(self.stderr, "replace")
