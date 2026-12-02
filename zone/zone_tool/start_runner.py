"""Ask launchd to start the runner of a queue outside the client's process tree."""
import os
import subprocess
from pathlib import Path

from codeteam_buildq_labels import buildq_labels

# The checkout holding bin/codeteam-buildq, whose installed launchd jobs may serve the queue.
ROOT = Path(__file__).resolve().parents[2]


def start_runner(q: Path, agents: "Path | None" = None) -> "str | None":
    """Ask launchd to kickstart the installed job that serves q, outside the client's process tree, so a tree kill
    does not take the runner and its jobs with it. The job's label comes from the plists in agents (default
    ~/Library/LaunchAgents) that run this checkout's bin/codeteam-buildq on q (share/codeteam_buildq_labels.py).
    CODETEAM_BUILDQ_LAUNCH, when set, is run instead of launchctl for any queue, including scratch queues; a leading
    ~ or ~user in it is expanded as os.path.expanduser does.
    Return None if the command succeeds, or the reason it failed."""
    agents = agents or Path.home() / "Library" / "LaunchAgents"
    launch = os.path.expanduser(os.environ.get("CODETEAM_BUILDQ_LAUNCH", ""))
    # .runner.lock lets at most one runner serve q, so the first label is safe; refusing would leave q with no runner.
    label = next(iter(buildq_labels(ROOT, q, agents)), None)
    if not label and not launch:
        return (f"cannot start a runner for {q}: no installed launchd job in {agents} serves it; "
                "set CODETEAM_BUILDQ_LAUNCH to start a runner for this queue")
    argv = [launch or "/bin/launchctl", "kickstart"] + ([f"gui/{os.getuid()}/{label}"] if label else [])
    try:
        r = subprocess.run(argv, capture_output=True, text=True, input="", cwd="/", start_new_session=True,
                           env=dict(os.environ, CODETEAM_QUEUE_DIR=str(q)))
    except OSError as e:
        return f"cannot start the runner: {e}"
    out = (r.stderr or r.stdout or "").strip()
    if r.returncode == 0:
        return None
    if label and (r.returncode == 113 or "Could not find service" in (r.stdout or "") + (r.stderr or "")):
        plist = agents / f"{label}.plist"
        return (f"build-queue runner job {label} ({plist}) is not loaded in launchd "
                f"({' '.join(argv)}: exit {r.returncode}: {out}); Bob installs it: "
                f"launchctl bootstrap gui/{os.getuid()} {plist}")
    return f"cannot start the runner: {' '.join(argv)} exited {r.returncode}: {out}"
