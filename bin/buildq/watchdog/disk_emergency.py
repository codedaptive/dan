import shlex
import subprocess
import time
from pathlib import Path

from buildq.watchdog.constants import COMPILE_CACHE, EMERGENCY_GB
from buildq.watchdog.free_gb import free_gb
from buildq.watchdog.notify import notify
from buildq.watchdog.old_generations import old_generations
from buildq.watchdog.sccache_cap import sccache_cap
from buildq.watchdog.snapshot_dates import snapshot_dates
from buildq.watchdog.tell_bob import tell_bob
from buildq.watchdog.trim_sccache import trim_sccache


def disk_emergency(free=None, run=subprocess.run, cache=None, sccache=None, cap=None, trash=None,
                   spawn=subprocess.Popen, say=None, teams=None, devlop=None):
    """Below EMERGENCY_GB free (Bob's standing permission, creator #4178): deletes Time Machine's local snapshots,
    moves the compile cache's old generations to a trash folder beside the cache and removes them in the background,
    and trims sccache to its cap. Tells Bob in one line when anything went. Returns the lines it logged."""
    have = (free or free_gb)()
    if have >= EMERGENCY_GB:
        return []
    done, failed = [], []
    for date in snapshot_dates(run):
        r = run(["tmutil", "deletelocalsnapshots", date], capture_output=True, text=True)
        if r.returncode:
            failed.append(f"Time Machine snapshot {date} not deleted: {(r.stderr or r.stdout or '').strip()[:200]}")
        else:
            done.append(f"deleted Time Machine local snapshot {date}")
    old = old_generations(cache)
    if old:
        trash_dir = Path(trash or Path(cache or COMPILE_CACHE).parent.parent / ".codeteam-trash")
        trash_dir.mkdir(exist_ok=True)
        moved = []
        for p in old:
            try:
                p.rename(trash_dir / f"{time.strftime('%Y%m%d-%H%M%S')}-{p.name}")
            except OSError as e:
                failed.append(f"compile cache {p.name} not removed: {e}")
                continue
            moved.append(p.name)
        if moved:
            spawn(["sh", "-c", f"rm -rf {shlex.quote(str(trash_dir))}/*"], stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL, start_new_session=True)
            done.append(f"removing compile cache generation {', '.join(moved)} (the newest stays)")
    cap = sccache_cap(teams, devlop) if cap is None else cap
    if cap:
        n, freed = trim_sccache(cap, sccache)
        if n:
            done.append(f"removed sccache's {n} oldest files ({freed / 1e9:.1f} GB) beyond its {cap / 2 ** 30:.0f} GiB "
                        "cap")
    stamp = time.strftime('%Y-%m-%d %H:%M:%S')
    for line in done + failed:
        print(f"{stamp} disk emergency ({have:.0f} GB free): {line}", flush=True)
    if done:
        (say or tell_bob)(f"watchdog, {have:.0f} GB free (below {EMERGENCY_GB}; your standing permission, creator "
                          f"#4178): {'; '.join(done + failed)}.")
    elif failed:
        notify("codeteam watchdog: disk emergency", "; ".join(failed)[:300])
    return done + failed
