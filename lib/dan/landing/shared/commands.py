from pathlib import Path
from typing import NamedTuple

from dan.model.errors import ProcessError, TextError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.zone.ports import local_time

TRAILER = "Landed-By: codeteam land-one"
MADE_BY = "Made-By: codeteam-land"
LAND_TOOL_ENV = "CODETEAM_LAND_TOOL"
# Build output a new work order tree is warm-cloned with: only folders lanes build into (zone.mk's WARM_DIRS is
# cargo-target). Never `target`: lanes and, for a CODETEAM_CARGO_TARGET=1 team, the landing tool's own builds
# (D488) go to cargo-target/; a clone's target/ is other cargo output, and each clone pinned a 30 GB generation of
# land/itest's (tessera #3905, 2026-11-12: the disk filled).
WARM_DIRS = ("cargo-target", ".build", "node_modules")
# Build output the ZIT root walk skips (zit_passes): zone.mk's CLEAN_DIRS plus node_modules, whose tests are its dependencies', not the zone's.
BUILD_OUTPUT_DIRS = ("cargo-target", "target", ".build", "DerivedData", "node_modules")
CONFLICT, GATE, REFUSED = 2, 3, 5
# The folder under team.dir holding each zone's security findings from joined request folders, filed at its publish.
SECURITY_HELD_DIR = "security-held"
NOT_MOVED = "not moved to v5.4: run migrate-v54"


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
