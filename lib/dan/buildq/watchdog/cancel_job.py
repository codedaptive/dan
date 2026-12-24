"""Cancel one queued build job with `zone-tool job cancel`, for the queue sweep. A zone-tool that fails (an import error
in a sparse tree, say) prints nothing on stdout, so a check for "cancelled" in stdout cannot tell a crash from "not
cancelled"; a non-zero exit is logged here, with the last line of its stderr, and counts as not cancelled."""
from dan.paths.env_name import env_name
from dan.timefmt.stamp import Stamp, stamp


def cancel_job(ports, ticket, q) -> bool:
    """True when zone-tool cancelled `ticket` in the queue folder `q`; a failed run is logged and returns False."""
    r = ports.proc.run([str(ports.root / "bin" / "zone-tool"), "job", "cancel", ticket],
                       env={**ports.env, env_name("CODETEAM_QUEUE_DIR"): str(q)})
    if r.returncode != 0:
        last = next((line.strip() for line in reversed(r.error_text().splitlines()) if line.strip()), "(no stderr)")
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} queue: cancel {ticket} failed: exit {r.returncode}: {last}",
              flush=True)
        return False
    return "cancelled" in r.text()
