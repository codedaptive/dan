import subprocess

from buildq.watchdog.constants import SNAPSHOT_DATE


def snapshot_dates(run=subprocess.run):
    """The dates of Time Machine's local snapshots (tmutil listlocalsnapshotdates), oldest first."""
    r = run(["tmutil", "listlocalsnapshotdates", "/"], capture_output=True, text=True)
    return sorted(x.strip() for x in (r.stdout or "").splitlines() if SNAPSHOT_DATE.fullmatch(x.strip()))
