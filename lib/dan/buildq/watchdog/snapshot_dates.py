from dan.buildq.watchdog.constants import SNAPSHOT_DATE


def snapshot_dates(ports):
    """The dates of Time Machine's local snapshots (tmutil listlocalsnapshotdates), oldest first."""
    r = ports.proc.run(["tmutil", "listlocalsnapshotdates", "/"])
    return sorted(x.strip() for x in (r.text()).splitlines() if SNAPSHOT_DATE.fullmatch(x.strip()))
