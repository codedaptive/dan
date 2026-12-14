"""`codeteam-buildq install`: writes the build queue runner's launchd job from this Mac's home and this checkout, and
loads it (SPEC-launchd-labels 1.3, 3.2).

Keys whose reason is not plain from the key:
- ProgramArguments runs bin/codeteam-buildq under ports.python, the 3.11+ interpreter codeteam-buildq re-execs into,
  with --standby: launchd's copy waits for the queue's runner lock, so it never fights a runner that zone-tool or
  codeteam-slot started, and takes over when that runner dies.
- ProcessType Interactive: launchd's Standard class runs the job and everything it starts at a lower priority with
  coalesced timers, which slows every build the runner starts.
- Every path is absolute, made from ports.home and the checkout: launchd does not expand a tilde.
- No CODETEAM_QUEUE_DIR: the runner uses its default queue, <checkout>/run/queue, and share/codeteam_buildq_labels.py
  and zone/zone_tool/start_runner.py find the job by its program path and that queue.
- No WorkingDirectory: launchd starts the job in /.
"""
import plistlib

from dan.buildq.install_job import install_job
from dan.model.jobs import PREFIX as LABEL_PREFIX


def install(ports) -> str:
    label = f"{LABEL_PREFIX}.codeteam-buildq"
    home = ports.home
    log = str(ports.root / "run" / "buildq.log")
    program = ports.root / "bin" / "codeteam-buildq"
    return install_job(ports, label, program, plistlib.dumps({
        "Label": label,
        "ProgramArguments": [ports.python, str(program), "--standby"],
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
