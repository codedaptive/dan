"""The deck's sources read into one snapshot dict: collect() and the Cache and DiskScanner its callers
keep.

The deck only reads. Nothing here takes, tests or releases a flock (the build queue runner's lock included) or runs
lsof or any git command (it runs `ps`, herdr's list commands and DiskScanner's `du`). Each build queue is read from
its job files, queue.toml, queue-runner.json and restart/stages records; each team's landing from land's record
files. The one thing written is DiskScanner's per-team cache
`<team home>/v2/deck/disk.json` (via a .tmp file, creating only the `deck` folder). Every reader returns None, an
empty value or "?" when its source fails, so one broken source never stops a refresh. The snapshot is plain JSON
(str paths, epoch floats, ints, bools, None). collect is defined here, so codeteam2.deck.collect.collect is the
function and the package's own globals are the ones it looks up.
"""
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from ...team import CT_HOME
from .. import model
from ..read_savings import read_savings
from ..savings_by_day import savings_by_day
from ..savings_teams import savings_teams
from ._builds import _builds
from ._load_team import _load_team
from ._start_herdr import _start_herdr
from ._team_row import _team_row
from .cache import Cache
from .disk_scanner import DiskScanner
from .queue_dirs import queue_dirs
from .read_landing import read_landing
from .read_ps import read_ps
from .read_running_batch import read_running_batch
from .team_manifests import team_manifests

# The herdr session codeteam teams run in unless their manifest says otherwise (herdr.Herdr's default); its
# pane and agent lists are fetched while the manifests load.
DEFAULT_HERDR_SESSION = "codeteam"


def _read_ps(text):
    """(read_ps of text, or of a `ps` run when text is None; the error when ps fails, else None)."""
    if text is None:
        try:
            text = subprocess.run(["ps", "-axo", "pid,etime,args"], capture_output=True, text=True, timeout=5,
                                  check=True).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return None, f"ps: {e}"
    return read_ps(text), None


def collect(names=(), *, teams_dir=None, now=None, herdr=None, ps_text=None, queue_dir=None,
            queue_conf=None, metrics_dir=None, projects_dir=None, cache=None, thresholds=None, disk=None,
            tasks_dir=None, state_dir=None):
    """One snapshot of the named teams (all of team_manifests(teams_dir) when none are named) with model.derive's flags and
    alerts. Every directory defaults to the live one; tests over a fixture pass their own. disk is a
    DiskScanner.result(): its entry for a team replaces what the team's disk.json says (and gives a team with no
    v2 folder its disk). ps (when its 5 s interval is due), and the pane and agent lists of the default herdr session
    (or of `herdr` when given), run in threads while the teams load; a team in another session fetches its own.
    queue_dir is the build queue folder, or a list of them (else $CODETEAM_QUEUE_DIR, one folder or several joined by
    os.pathsep, else run/queue under CT_HOME and then under each manifest's repo: queue_dirs); queue_conf configures
    the first folder (else $CODETEAM_QUEUE_CONF), and every other folder reads queue.toml in its own parent. Each
    runner's state is read from queue-runner.json in its folder's parent. builds["queues"] holds, in folder order,
    each folder that holds a job or has a live runner, labelled with its checkout's name; a folder that is missing,
    or empty with no live runner, is left out. tasks_dir is Claude Code's task lists folder (else ~/.claude/tasks), read for each team's milestone list. state_dir holds
    the tools' savings.jsonl folders (else ~/.local/state); their last seven days, placed under every manifest's team whatever names shows and read at most every 30 s, are
    "savings" (no key when none of their lines fall in those days). A team whose root holds a `land` folder gets
    "landing", read_landing of it at most every 5 s, with the wos of the integration batches the build queues' stage
    records show running now (read_running_batch)."""
    started = time.monotonic()
    now = time.time() if now is None else now
    cache = cache or Cache()
    cache.clock = now
    errors = []
    manifests = team_manifests(teams_dir)
    with ThreadPoolExecutor(max_workers=6) as pool:
        ctx = SimpleNamespace(
            now=now, cache=cache, herdr=herdr, views={}, errors=errors, pool=pool, alive=None,
            projects=Path(projects_dir or Path.home() / ".claude" / "projects"), project_dirs=None,
            tasks=Path(tasks_dir or Path.home() / ".claude" / "tasks"),
            metrics=Path(metrics_dir or os.environ.get("CLAUDE_METRICS_DIR")
                         or Path.home() / "devlop" / "ddfactory" / "control" / "gauntlet" / "statusline"),
            queue_dirs=partial(queue_dirs, queue_dir, manifests, home=CT_HOME),
            queue_conf=queue_conf or os.environ.get("CODETEAM_QUEUE_CONF"))
        # ps every 5 s, the spec's cadence; a ps_text the caller gives is always the one parsed.
        ps_job = pool.submit(_read_ps, ps_text) if ps_text is not None else \
            ctx.cache.every("ps", now, 5, lambda: pool.submit(_read_ps, None))
        _start_herdr(ctx, DEFAULT_HERDR_SESSION)
        teams = [_team_row(ctx, p) for p in manifests if not names or p.stem in names]
        state = Path(state_dir or Path.home() / ".local" / "state")
        days = ctx.cache.every("savings", now, 30, lambda: savings_by_day(read_savings(state), savings_teams(
            manifests, teams, lambda p: _load_team(ctx.cache, p)[0]), now))
        ps, ps_error = ps_job.result()
        if ps_error:
            errors.append(ps_error)
        ctx.alive = None if ps is None else set(ps)
        running = read_running_batch([folder for _label, folder in ctx.queue_dirs()], ctx.alive)
        for team in teams:
            team["disk"] = ((disk or {}).get("teams") or {}).get(team["name"]) or team.get("disk")
            land = Path(team["root"]) / "land" if isinstance(team.get("root"), str) else None
            if land and land.is_dir():
                team["landing"] = ctx.cache.every(("landing", team["root"]), now, 5,
                                                  partial(read_landing, land, running, now))
        disks = [t["disk"]["at"] for t in teams if t.get("disk") and t["disk"].get("at")]
        snap = {"version": 1, "at": now, "took_s": 0.0, "errors": errors,
                "volume": {"free_gb": next((t["free_gb"] for t in teams if t.get("free_gb") is not None), None)},
                "teams": teams, "builds": _builds(ctx, teams, ps), "disk_at": max(disks, default=None), "alerts": []}
        if days:
            snap["savings"] = days
    cache.prune(now)
    snap["took_s"] = round(time.monotonic() - started, 3)
    return model.derive(snap, now, thresholds)


__all__ = ["Cache", "DiskScanner", "collect"]
