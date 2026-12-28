"""Shared failures for Dan’s workflows and side-effect ports."""
from __future__ import annotations


class JjError(Exception):
    # ccwuji's parsed answer when the error is a ccwuji refusal (codeteam_ccwuji) or rework's nothing-to-squash, so a
    # caller can read its outcome; else None.
    answer = None


class PublishRefused(JjError):
    def __init__(self, base, expected, position, checked_out: tuple[str, ...] = ()):
        detach = ", ".join(f"git -C {path} switch --detach" for path in checked_out)
        super().__init__(
            f"base {base} is checked out in {', '.join(checked_out)}; {detach}, then repeat" if checked_out
            else f"base {base} is at {position}, not {expected}; nothing moved")
        self.base = base
        self.expected = expected
        self.position = position
        self.checked_out = checked_out


class TerminalError(Exception):
    def __init__(self, kind: str, message: str = "", hint: str = ""):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message
        self.hint = hint


class HerdrError(Exception):
    def __init__(self, code, message=""):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class Refused(Exception):
    """The session could not take the message now (blocked, gone); the loop holds it until something
    changes for the session (its herdr status, or a completed turn), then tries again."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class LockStall(Exception):
    """A job file write could not take Q/.lock: the write did not happen. `ticket` is the job being written. The
    message says why: the wait gave up after `seconds`, or, with `cause`, the error that kept the lock from being
    taken. Every message names Q/.lock."""

    def __init__(self, ticket: str, seconds: float, cause: Exception | None = None):
        super().__init__(f"gave up waiting {seconds:g} s for Q/.lock to write job {ticket}" if cause is None
                         else f"could not take Q/.lock to write job {ticket}: {cause}")
        self.ticket = ticket


class CouldNotRunRefusal(str):
    """guard_run's refusal when the check could not run; cmd_job_submit exits COULD_NOT_RUN for it."""


class InstallFailed(Exception):
    """A queue service could not be installed. The message names the label and reason."""


class ToolNotFound(Exception):
    """The slot client found no real tool outside the wrapper directories."""


class QueueUnavailable(Exception):
    """The queue cannot give this build a turn; the message is the reason printed to the user."""


class Denied(Exception):
    """A refusal: str(e) is its text; e.ask is None or the refused (path, kind) that ask_orc may name."""

    def __init__(self, what, ask=None):
        super().__init__(what)
        self.ask = ask


class WujiRefused(JjError):
    """A parsed refusal. Extra fields such as paused_folder and refused_paths survive."""
    def __init__(self, answer: dict, *, verb: str = ""):
        from .history import Refusal
        self.answer = answer
        value = answer.get("outcome")
        try:
            self.outcome = Refusal(value)
        except ValueError:
            self.outcome = value
        super().__init__(f"ccwuji {answer.get('verb', verb)} {value}: {'; '.join(answer.get('lines', ()))}"
                         + (f"; stderr: {answer['stderr']}" if verb and answer.get("stderr") else ""))


class PolicyFault(Exception):
    def __init__(self, outcome: str, detail: str = "") -> None:
        super().__init__(outcome)
        self.outcome = outcome
        self.detail = detail


class JinError(Exception):
    """Jin could not start or did not return a usable answer."""


class ClockError(ValueError):
    """A duration or wall timestamp cannot be represented."""


class FileError(OSError):
    """A failed file operation, retaining errno and the filename for caller diagnostics."""


class TextError(ValueError):
    """An invalid UTF-8 record."""


class ManifestError(ValueError):
    """Invalid TOML, with the parser's original diagnostic."""


class ManifestDepthError(RuntimeError):
    """Excessive nesting, which only some manifest readers tolerate."""


class MailError(Exception):
    """The message database or its log could not be read or written."""


class LaunchdError(Exception):
    """A job operation failed outside a reinstall."""


class NetworkError(Exception):
    """The request failed. HTTP responses retain their status."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class TmuxError(Exception):
    """The tmux command failed or gave an unreadable answer."""


class ProcessError(Exception):
    """Cannot start or signal a program, or it exceeded its deadline."""

    def __init__(self, message: str, *, timeout: float | None = None, output: bytes = b"", stderr: bytes = b""):
        super().__init__(message)
        self.timeout = timeout
        self.output = output
        self.stderr = stderr


class GitError(JjError):
    def __init__(self, message: str, code: int | None = None, stdout: bytes = b"", stderr: bytes = b""):
        super().__init__(message)
        self.code = code
        self.stdout = stdout
        self.stderr = stderr


class FalsyMarker:
    """A distinct sentinel for an unavailable value, false in a condition."""

    def __bool__(self):
        return False


class WujiRecordFault(JjError):
    def __init__(self, path, reason: str):
        super().__init__(f"{path} cannot be read ({reason}): cut the folder again")
        self.path = path
        self.reason = reason
