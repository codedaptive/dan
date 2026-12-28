"""Discard settled job environments and explain runner outages."""
from __future__ import annotations
import re
import plistlib
from xml.parsers.expat import ExpatError
from pathlib import Path

from dan.model.jobs import LABELS, PREFIX, OLD_PREFIX
from dan.paths.landing import QUEUE_RUN_LOG


# A cancel settles a job as state "broken" with reason "cancelled"; there is no cancelled state.
_SETTLED = ("done", "broken")


def settled_env(job: dict) -> dict:
    """A copy of a settled job that has an `env` key, with env `{}` (a copy even when env is already empty, so the
    caller's dict is never changed); any other job, itself."""
    if job.get("state") in _SETTLED and "env" in job:
        return {**job, "env": {}}
    return job


def clean_settled_env(queue) -> int:
    """For each job in `queue.all()` whose env settled_env would empty, `queue.update` it to env `{}` while it is
    still in the state it was read in. The number of jobs written; one whose state changed in between is not."""
    written = 0
    for job in queue.all():
        if settled_env(job).get("env") != job.get("env"):
            written += queue.update(job["ticket"], {"env": {}}, expect=job["state"]) is not None
    return written


TOP_STATE = re.compile(r"^\tstate = (.+)$", re.M)            # the job's own line; nested ones have two tabs
LAST_EXIT = re.compile(r"^\tlast exit code = (.+)$", re.M)
LOGS = {"landing": QUEUE_RUN_LOG, "recheck": "recheck-run.log", "validation": "validate-run.log"}


def runner_down_note(problem: str, printed: str, root: Path, manifest: Path) -> str:
    """The note for `problem` ("landing queue runner not running"), given `printed` (the job's `launchctl print`
    output), the team's folder `root` and its manifest."""
    state, code = TOP_STATE.search(printed), LAST_EXIT.search(printed)
    said = [state.group(1).strip()] if state else []
    exit_code = code.group(1).strip() if code else ""
    if exit_code and exit_code not in ("0", "(never exited)"):
        said.append(f"last exit code {exit_code}, so it exits at start and launchd starts it again")
    launchd = f" (launchd: {', '.join(said)})" if said else ""
    log = Path(root) / "land" / LOGS.get(problem.split(" ")[0], QUEUE_RUN_LOG)
    return (f"watchdog: {problem}{launchd}. Its log is {log}. Once the cause is gone, "
            f"`codeteam-land {manifest} service install` starts the runners again.")


def runner_jobs(repo: Path, agents: Path, *, files) -> list[tuple[Path, str]]:
    """(manifest with ~ expanded, subcommand) of each runner job in agents whose program is repo's bin/codeteam-land, in job file
    name order, read under both label prefixes. A job is the four ProgramArguments codeteam-land installs: Python, the
    program, the manifest, the subcommand. A job file that cannot be read is skipped, since launchd cannot run it
    either. When a job's file name after its prefix is kept under both prefixes, only the PREFIX one is returned,
    so a promote restarts each runner once; the pick is made after the read and program checks, so another checkout's
    or an unreadable PREFIX job never hides this checkout's OLD_PREFIX one."""
    program = files.realpath(Path(repo) / "bin" / "codeteam-land")
    kept = {}
    for plist in sorted(path for label in LABELS for path in files.glob(agents, f"{label}.*.plist")):
        try:
            args = plistlib.loads(files.read_bytes(plist)).get("ProgramArguments", [])
        except (OSError, ValueError, ExpatError):
            continue
        if len(args) == 4 and files.realpath(args[1]) == program:
            kept[plist.name] = (Path(files.expanduser(args[2])), args[3])
    new = f"{PREFIX}."
    return [job for name, job in kept.items()
            if name.startswith(new) or new + name.removeprefix(f"{OLD_PREFIX}.") not in kept]
