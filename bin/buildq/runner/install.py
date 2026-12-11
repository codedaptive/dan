"""`codeteam-buildq install`: writes the build queue runner's launchd job from this Mac's home and this checkout, and
loads it (SPEC-launchd-labels 1.3, 3.2).

Keys whose reason is not plain from the key:
- ProgramArguments runs bin/codeteam-buildq under sys.executable, the 3.11+ interpreter codeteam-buildq re-execs into,
  with --standby: launchd's copy waits for the queue's runner lock, so it never fights a runner that zone-tool or
  codeteam-slot started, and takes over when that runner dies.
- ProcessType Interactive: launchd's Standard class runs the job and everything it starts at a lower priority with
  coalesced timers, which slows every build the runner starts.
- Every path is absolute, made from Path.home() and the checkout: launchd does not expand a tilde.
- No CODETEAM_QUEUE_DIR: the runner uses its default queue, <checkout>/run/queue, and share/codeteam_buildq_labels.py
  and zone/zone_tool/start_runner.py find the job by its program path and that queue.
- No WorkingDirectory: launchd starts the job in /.
"""
import os
from pathlib import Path
import plistlib
import sys

from codeteam_runner_jobs import LABEL_PREFIX

from buildq.repo_root import ROOT
from buildq.watchdog.launchd_reinstall import launchd_reinstall
from buildq.watchdog.retire_old_jobs import retire_old_jobs


def install() -> None:
    label = f"{LABEL_PREFIX}.codeteam-buildq"
    home = Path.home()
    plist = home / "Library" / "LaunchAgents" / f"{label}.plist"
    log = str(ROOT / "run" / "buildq.log")
    program = ROOT / "bin" / "codeteam-buildq"
    # SPEC-launchd-labels 3.2: the old-prefix job of this label is booted out whatever it runs, and every other
    # old-prefix job whose plist runs this checkout's runner, whatever its suffix; another checkout's suffixed job is
    # left alone. While any of them stays loaded the install is refused before any plist is written, so a plist
    # already in place (the running job's) is left as it is.
    loaded = retire_old_jobs(label, program, plist.parent, os.getuid())
    if loaded is not None:
        print(f"{label} not installed: {loaded} is still loaded after its bootout", file=sys.stderr)
        sys.exit(1)
    # A new home has no LaunchAgents folder yet, and a new checkout no run folder; launchd cannot open a log in a
    # folder that does not exist, so the job would never start.
    plist.parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "run").mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps({
        "Label": label,
        "ProgramArguments": [sys.executable, str(program), "--standby"],
        "EnvironmentVariables": {
            "PATH": f"{home}/.cargo/bin:/opt/homebrew/bin:{home}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(home),
        },
        "ProcessType": "Interactive",
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": log,
        "StandardErrorPath": log,
    }))
    # On a reason the new plist goes too, since RunAtLoad would load it at login (SPEC-launchd-labels 3.2).
    reason = launchd_reinstall(label, plist, os.getuid())
    if reason is not None:
        plist.unlink(missing_ok=True)
        print(f"{label} not installed: {reason}", file=sys.stderr)
        sys.exit(1)
    print(f"installed {label}")
