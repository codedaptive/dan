import os
from pathlib import Path
from typing import NamedTuple

from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError, ProcessError, TextError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.zone.ports import local_time

MADE_BY = "Made-By: codeteam-land"
LAND_TOOL_ENV = "CODETEAM_LAND_TOOL"
CONFLICT, GATE, REFUSED, NOT_LANDED = 2, 3, 5, 7
SECURITY_HELD_DIR = "security-held"


def tool_path(ports: LandingPorts, path: str | None, sep: str = os.pathsep) -> str:
    """The landing tool's own dirs, then `path` split on `sep`, joined with `sep`, each entry once.

    With sep ":" Homebrew's bin joins the tool's dirs and /usr/bin and /bin go behind `path`. One list for the tool's
    PATH at load (open_landing) and the runner plists' PATH (service_plist), so a codeteam-land started by a session
    runs its steps with the same dirs as one started by launchd: ~/.local/bin holds cctao, which tool-check needs, and
    ccwuji, ts and ccjin, which team check commands may call (when cctao is in neither place, a G7 tool-check step is
    refused with 'cctao is not on PATH nor in <home>/.local/bin')."""
    home = Path(ports.files.expanduser("~", strict=True))
    posix = sep == ":"
    return sep.join(
        dict.fromkeys(
            [
                str(ports.here),
                str(ports.here.parent / "v2" / "bin"),
                str(home / ".cargo" / "bin"),
                *(["/opt/homebrew/bin"] if posix else []),
                str(home / ".local" / "bin"),
                *(path.split(sep) if path is not None else []),
                *(["/usr/bin", "/bin"] if posix else []),
            ]
        )
    )


def die(ports: LandingPorts, msg, code=REFUSED):
    ports.emit(msg, file=ports.stderr())
    raise SystemExit(code)


def now(ports: LandingPorts):
    return local_time(ports.clock).isoformat(timespec="seconds")


class CommandResult(NamedTuple):
    args: list
    returncode: int
    stdout: str
    stderr: str


def strict_text(data: bytes) -> str:
    """Preserve the original command reader's UnicodeDecodeError on malformed output."""
    try:
        return record_text(data, "strict")
    except TextError as error:
        raise error.__cause__ from None


def command_text(ports: LandingPorts, argv, *, cwd=None, env=None, timeout=None):
    """Run with inherited input, strict UTF-8 and text-mode newlines."""
    try:
        result = ports.proc.run(argv, cwd=cwd, env=env, stdin=None, timeout=timeout)
        return CommandResult(argv, result.returncode, strict_text(result.stdout), strict_text(result.stderr))
    except ProcessError as error:
        if isinstance(error.__cause__, (OSError, ValueError)):
            raise error.__cause__ from None
        raise


def run(ports: LandingPorts, cwd, *args, check=True, env=None, timeout=None):
    r = command_text(ports, list(args), cwd=cwd, env=env, timeout=timeout)
    if check and r.returncode:
        die(ports, f"{' '.join(args)} failed in {cwd}:\n{r.stdout}{r.stderr}", 1)
    return r


def spawn(ports: LandingPorts, cmd, env=None):
    """A notice: started and not waited for (problem 24, 2026-11-08: a `codeteam2 say` past its 60 s timeout at load 80
    killed the queue runner on three teams)."""
    try:
        ports.proc.spawn_detached(["/bin/sh", "-c", cmd], env=env)
    except ProcessError as e:
        ports.emit(f"notice not sent ({e}): {cmd[:200]}", file=ports.stderr())


def git(ports: LandingPorts, cwd, *args, check=True, env=None, timeout=None):
    """Identify the landing tool to ref hooks, including ref writes in migration commands."""
    try:
        return run(
            ports,
            cwd,
            "git",
            *args,
            check=check,
            env=dict(ports.environment() if env is None else env, **{LAND_TOOL_ENV: "1"}),
            timeout=timeout,
        )
    except ProcessError as error:
        if (token := timed_out(error)) is None:
            raise
        raise GitError(f"git {args[0]} {token}", timeout=error.timeout) from error


def out(ports: LandingPorts, cwd, *args):
    return git(ports, cwd, *args).stdout.strip()
