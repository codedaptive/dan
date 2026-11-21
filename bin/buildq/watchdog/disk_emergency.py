import os
import shlex
import subprocess
import time
from pathlib import Path

from buildq.repo_root import ROOT
from buildq.watchdog.constants import (COMPILE_CACHE, EMERGENCY_GB, GENERATION, SCCACHE_DIR,
                                      SNAPSHOT_DATE, TEAMS)
from buildq.watchdog.free_gb import free_gb
from buildq.watchdog.notify import notify
from buildq.watchdog.sccache_cap import sccache_cap


def snapshot_dates(run=subprocess.run):
    """The dates of Time Machine's local snapshots (tmutil listlocalsnapshotdates), oldest first."""
    r = run(["tmutil", "listlocalsnapshotdates", "/"], capture_output=True, text=True)
    return sorted(x.strip() for x in (r.stdout or "").splitlines() if SNAPSHOT_DATE.fullmatch(x.strip()))


def old_generations(cache=None):
    """The compile cache's generation folders (v<major>.<minor>) other than the newest by version. Files (its lock,
    v1.validation) and folders by any other name are never returned."""
    root = Path(cache or COMPILE_CACHE)
    found = []
    for p in root.iterdir() if root.is_dir() else ():
        m = GENERATION.fullmatch(p.name)
        if m and p.is_dir() and not p.is_symlink():
            found.append(((int(m[1]), int(m[2])), p))
    return [p for _, p in sorted(found)[:-1]]


def trim_sccache(cap, cache=None):
    """Removes sccache's files, oldest modification first, until its folder holds no more than cap bytes. Returns
    (files removed, bytes freed)."""
    files, total = [], 0
    for folder, _, names in os.walk(cache or SCCACHE_DIR):
        for name in names:
            path = os.path.join(folder, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, path))
            total += st.st_size
    removed = freed = 0
    for _, size, path in sorted(files):
        if total - freed <= cap:
            break
        try:
            os.unlink(path)
        except OSError:
            continue
        removed += 1
        freed += size
    return removed, freed


def tell_bob(text):
    """One line to Bob on codeteam's General: kept in its log and shown as a herdr notice, costing no session a turn
    (codeteam2 say to the user)."""
    subprocess.run([str(ROOT / "v2" / "bin" / "codeteam2"), "say", str(TEAMS / "codeteam.toml"), "general",
                    "Orc-Codeteam", "NOTE", "Bob", text], capture_output=True, text=True, timeout=60)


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
