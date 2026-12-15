"""Command results used by the validation clone and by restart diagnostics."""
from dataclasses import dataclass
from signal import Signals

from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.proc import Proc


@dataclass(frozen=True)
class TextResult:
    returncode: int
    stdout: str
    stderr: str


def text_run(proc: Proc, argv, *, input=None, timeout=None, cwd=None, env=None) -> TextResult:
    result = proc.run(argv, cwd=cwd, env=env, stdin=None if input is None else input.encode(), timeout=timeout)
    return TextResult(result.returncode, record_text(result.stdout, "strict"), record_text(result.stderr, "strict"))


def checked(proc: Proc, argv, *, capture="both"):
    result = proc.run(argv, stdin=None, capture=capture)
    if result.returncode < 0:
        try:
            reason = f"with {Signals(-result.returncode)!r}"
        except ValueError:
            reason = f"with unknown signal {-result.returncode}"
        raise ProcessError(f"Command '{argv}' died {reason}.")
    if result.returncode:
        raise ProcessError(f"Command {argv!r} returned non-zero exit status {result.returncode}.")
    return result
