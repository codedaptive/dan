import shlex
from pathlib import Path

from dan.buildq.folders import COMPILATION_CACHE
from dan.buildq.watchdog.constants import EMERGENCY_GB
from dan.buildq.watchdog.free_gb import free_gb
from dan.buildq.watchdog.old_generations import old_generations
from dan.buildq.watchdog.sccache_cap import sccache_cap
from dan.buildq.watchdog.snapshot_dates import snapshot_dates
from dan.buildq.watchdog.trim_sccache import trim_sccache
from dan.timefmt.stamp import Stamp, stamp


def disk_emergency(ports, free=None, cache=None, sccache=None, cap=None, trash=None,
                   teams=None, devlop=None):
    """Below EMERGENCY_GB free (Bob's standing permission, creator #4178): deletes Time Machine's local snapshots,
    moves the compile cache's old generations to a trash folder beside the cache and removes them in the background,
    and trims sccache to its cap. Each action and each failure is a line in the watchdog's log; nobody is messaged.
    When free space is unknown (free returns None) it logs one line and does nothing. Returns the lines it logged."""
    have = (free or (lambda: free_gb(ports)))()
    if have is None:
        print(f"{stamp(ports.clock.now(), Stamp.LOG)} disk emergency: free space unknown; skipped", flush=True)
        return []
    if have >= EMERGENCY_GB:
        return []
    done, failed = [], []
    for date in snapshot_dates(ports):
        r = ports.proc.run(["tmutil", "deletelocalsnapshots", date])
        if r.returncode:
            failed.append(f"Time Machine snapshot {date} not deleted: {(r.error_text() or r.text() or '').strip()[:200]}")
        else:
            done.append(f"deleted Time Machine local snapshot {date}")
    cache = Path(cache or ports.home / COMPILATION_CACHE / "builtin")
    old = old_generations(ports.files, cache)
    if old:
        trash_dir = Path(trash or cache.parent.parent / ".codeteam-trash")
        ports.files.ensure_folder(trash_dir)
        moved = []
        for p in old:
            try:
                ports.files.move_atomic(p, trash_dir / f"{stamp(ports.clock.now(), Stamp.TICKET)}-{p.name}")
            except OSError as e:
                failed.append(f"compile cache {p.name} not removed: {e}")
                continue
            moved.append(p.name)
        if moved:
            ports.proc.spawn_detached(["sh", "-c", f"rm -rf {shlex.quote(str(trash_dir))}/*"])
            done.append(f"removing compile cache generation {', '.join(moved)} (the newest stays)")
    cap = sccache_cap(ports, teams, devlop) if cap is None else cap
    if cap:
        n, freed = trim_sccache(ports, cap, sccache)
        if n:
            done.append(f"removed sccache's {n} oldest files ({freed / 1e9:.1f} GB) beyond its {cap / 2 ** 30:.0f} GiB "
                        "cap")
    timestamp = stamp(ports.clock.now(), Stamp.LOG)
    for line in done + failed:
        print(f"{timestamp} disk emergency ({have:.0f} GB free): {line}", flush=True)
    return done + failed
