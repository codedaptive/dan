"""Cancel one queued build job with `zone-tool job cancel`, for the queue sweep. A zone-tool that fails (an import error
in a sparse tree, say) prints nothing on stdout, so a check for "cancelled" in stdout cannot tell a crash from "not
cancelled"; a non-zero exit is logged here, with the last line of its stderr, and counts as not cancelled."""

import os
import subprocess
import time

from buildq.repo_root import BIN


def cancel_job(ticket, q) -> bool:
    """True when zone-tool cancelled `ticket` in the queue folder `q`; a failed run is logged and returns False."""
    r = subprocess.run([str(BIN / "zone-tool"), "job", "cancel", ticket], capture_output=True, text=True,
                       env=dict(os.environ, CODETEAM_QUEUE_DIR=str(q)))
    if r.returncode != 0:
        last = next((line.strip() for line in reversed(r.stderr.splitlines()) if line.strip()), "(no stderr)")
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} queue: cancel {ticket} failed: exit {r.returncode}: {last}",
              flush=True)
        return False
    return "cancelled" in r.stdout
