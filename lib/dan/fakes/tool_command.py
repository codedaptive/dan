"""Run the text command contract on a shared in-memory process table."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from dan.model.errors import ProcessError, TextError
from dan.model.files import record_text
from dan.ports.proc import Proc


class TextResult(NamedTuple):
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


@dataclass
class FakeToolCommand:
    proc: Proc

    def __call__(
        self, args: list[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None
    ) -> TextResult:
        """Tool checks inherit stdin and preserve the diagnostic from a failed start."""
        try:
            result = self.proc.run(
                args,
                cwd=str(cwd) if cwd is not None else None,
                env=dict(env) if env is not None else None,
                stdin=None,
            )
        except ProcessError as error:
            if isinstance(error.__cause__, (OSError, ValueError)):
                raise error.__cause__ from None
            raise OSError(str(error)) from error
        try:
            return TextResult(
                args, result.returncode, record_text(result.stdout, "strict"), record_text(result.stderr, "strict")
            )
        except TextError as error:
            raise error.__cause__ from None
