"""Ask launchd to start the live-queue runner outside the client's process tree."""
import os
import subprocess
from pathlib import Path


# launchd owns this job so the runner is outside every client's process tree.
BUILDQ_LABEL = "com.bob.codeteam-buildq"
# The installed launchd job serves only this queue, hard-coded in its plist.
BUILDQ_LIVE_QUEUE = "/Users/bob/devlop/codeteam/run/queue"


def start_runner(q: Path) -> "str | None":
    """Ask launchd to start the live-queue runner outside the client's process tree, so a tree kill
    does not take the runner and its jobs with it. An override can serve any queue, including scratch queues.
    Return None if the command succeeds, or the reason it failed."""
    launch = os.environ.get("CODETEAM_BUILDQ_LAUNCH")
    if not launch and os.path.realpath(q) != os.path.realpath(BUILDQ_LIVE_QUEUE):
        return (f"cannot start a runner for {q}: launchd's job {BUILDQ_LABEL} serves {BUILDQ_LIVE_QUEUE}; "
                "set CODETEAM_BUILDQ_LAUNCH to start a runner for another queue")
    argv = [launch or "/bin/launchctl", "kickstart", f"gui/{os.getuid()}/{BUILDQ_LABEL}"]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, input="", cwd="/", start_new_session=True,
                           env=dict(os.environ, CODETEAM_QUEUE_DIR=str(q),
                                    CODETEAM_BUILDQ_LOG=str(q.parent / "buildq.log")))
    except OSError as e:
        return f"cannot start the runner: {e}"
    out = (r.stderr or r.stdout or "").strip()
    if r.returncode == 0:
        return None
    if r.returncode == 113 or "Could not find service" in (r.stdout or "") + (r.stderr or ""):
        return (f"build-queue runner job {BUILDQ_LABEL} is not loaded in launchd "
                f"({' '.join(argv)}: exit {r.returncode}: {out}); Bob installs it: "
                f"launchctl bootstrap gui/{os.getuid()} ~/Library/LaunchAgents/{BUILDQ_LABEL}.plist")
    return f"cannot start the runner: {' '.join(argv)} exited {r.returncode}: {out}"
