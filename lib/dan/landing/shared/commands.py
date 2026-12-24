from pathlib import Path
from typing import NamedTuple

from dan.model.errors import ProcessError, TextError
from dan.model.files import record_text
from dan.paths.env_name import env_name
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.landing import LandingPorts
from dan.zone.ports import local_time

TRAILER = f"Landed-By: {NEW_STORED.author} land-one"
MADE_BY = f"Made-By: {NEW_STORED.made_by}"
LAND_TOOL_ENV = env_name("CODETEAM_LAND_TOOL")
WARM_DIRS = ("cargo-target", ".build", "node_modules")
# Build output the ZIT root walk skips (zit_passes): zone.mk's CLEAN_DIRS plus node_modules, whose tests are its dependencies', not the zone's.
BUILD_OUTPUT_DIRS = ("cargo-target", "target", ".build", "DerivedData", "node_modules")
CONFLICT, GATE, REFUSED = 2, 3, 5
SECURITY_HELD_DIR = "security-held"
V55_LANDING = (
    "v5.4 landing no longer exists. Under v5.5, run codeteam-land <manifest> squash <zone>. "
    "The landing tool lands the squash."
)


def tool_path(ports: LandingPorts, path: str) -> str:
    """`path` with the landing tool's own dirs in front and /usr/bin and /bin behind, each dir once.

    One list for the tool's PATH at load (path_env) and the runner plists' PATH (service_plist), so a codeteam-land
    started by a session runs its steps with the same dirs as one started by launchd: ~/.local/bin holds cctao, which
    tool-check needs, and ccwuji, ts and ccjin, which team check commands may call (when cctao is in neither place, a G7
    tool-check step is refused with 'cctao is not on PATH nor in <home>/.local/bin')."""
    return ":".join(
        dict.fromkeys(
            [
                str(ports.here),
                str(ports.here.parent / "v2" / "bin"),
                str(Path(ports.files.expanduser("~", strict=True)) / ".cargo" / "bin"),
                "/opt/homebrew/bin",
                str(Path(ports.files.expanduser("~", strict=True)) / ".local" / "bin"),
                *path.split(":"),
                "/usr/bin",
                "/bin",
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


def command_text(ports: LandingPorts, argv, *, cwd=None, env=None):
    """Run with inherited input, strict UTF-8 and text-mode newlines."""
    try:
        result = ports.proc.run(argv, cwd=cwd, env=env, stdin=None)
        return CommandResult(argv, result.returncode, strict_text(result.stdout), strict_text(result.stderr))
    except ProcessError as error:
        if isinstance(error.__cause__, (OSError, ValueError)):
            raise error.__cause__ from None
        raise


def run(ports: LandingPorts, cwd, *args, check=True, env=None):
    r = command_text(ports, list(args), cwd=cwd, env=env)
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


def git(ports: LandingPorts, cwd, *args, check=True, env=None):
    """Identify the landing tool to ref hooks, including ref writes in migration commands."""
    return run(
        ports,
        cwd,
        "git",
        *args,
        check=check,
        env=dict(ports.environment() if env is None else env, **{LAND_TOOL_ENV: "1"}),
    )


def out(ports: LandingPorts, cwd, *args):
    return git(ports, cwd, *args).stdout.strip()
