"""The deck's sources read into one snapshot dict: collect() and the Cache its callers keep.

The deck only reads: nothing here writes a file. Nothing here takes, tests or releases a flock (the build queue runner's lock
included) or runs any git command. It runs one targeted `lsof` per `ps` run for the tool pids, if any,
plus herdr's list commands and shared's disk_free_gib (osascript) for the free space of the volume holding the
home folder, reusing any list or volume job still in flight from an earlier pass. Each build queue is read from
its job files, queue.toml, queue-runner.json and restart/stages records; each team's landing from land's record
files. Every reader returns None, an empty value or "?" when its source fails, so one broken source never stops a
refresh. The snapshot is plain JSON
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

from dan.team.constants import CT_HOME
from .. import model
from ..read_savings import read_savings
from ..savings_by_day import savings_by_day
from ..savings_teams import savings_teams
from ._bounded import _bounded
from ._builds import _builds
from ._free_gb import _free_gb
from ._load_team import _load_team
from ._start_herdr import _start_herdr
from ._team_row import _team_row
from .add_landing import add_landing
from .cache import Cache
from .queue_dirs import queue_dirs
from .read_lsof import read_lsof
from .read_ps import read_ps
from .team_manifests import team_manifests
from .tool import TOOL

DEFAULT_HERDR_SESSION = "codeteam"
PS_TIMEOUT_S = 10
PS_WAIT_S = 15
VOLUME_WAIT_S = 15


def _read_ps(text, lsof_text=None):
    """(read_ps of text, or of a `ps` run when text is None; the error when ps fails, else None)."""
    live = text is None
    if live:
        try:
            text = subprocess.run(["ps", "-axo", "pid,etime,args"], capture_output=True, text=True,
                                  check=True, timeout=PS_TIMEOUT_S).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return None, f"ps: {e}"
    ps = read_ps(text)
    if live:
        pids = [str(pid) for pid, p in ps.items() if TOOL.search(p["args"])]
        if pids:
            try:
                lsof_text = subprocess.run(["lsof", "-Fpfn", "-p", ",".join(pids)], capture_output=True,
                                           text=True, errors="replace", timeout=5).stdout
            except (OSError, subprocess.SubprocessError):
                return ps, None
    for pid, details in read_lsof(lsof_text or "").items():
        if pid in ps:
            ps[pid].update(details)
    return ps, None


def collect(names=(), *, teams_dir=None, now=None, herdr=None, ps_text=None, lsof_text=None, queue_dir=None,
            queue_conf=None, metrics_dir=None, projects_dir=None, cache=None, thresholds=None,
            tasks_dir=None, state_dir=None):
    """One snapshot of the named teams (all of team_manifests(teams_dir) when none are named) with model.derive's flags and
    alerts. Every directory defaults to the live one; tests over a fixture pass their own. "volume"
    holds the free GiB of the volume holding the home folder, read once per pass. ps (when its 5 s interval is due), and the pane and agent lists of the default herdr session
    (or of `herdr` when given), run in threads while the teams load; a team in another session fetches its own.
    queue_dir is the build queue folder, or a list of them (else $CODETEAM_QUEUE_DIR, one folder or several joined by
    os.pathsep, else run/queue under CT_HOME and then under each manifest's repo: queue_dirs); queue_conf configures
    the first folder (else $CODETEAM_QUEUE_CONF), and every other folder reads queue.toml in its own parent. Each
    runner's state is read from queue-runner.json in its folder's parent. builds["queues"] holds, in folder order,
    each folder that holds a job or has a live runner, labelled with its checkout's name; a folder that is missing,
    or empty with no live runner, is left out. tasks_dir is Claude Code's task lists folder (else ~/.claude/tasks), read for each team's milestone list (not for task_lists, which loop's functions find themselves). state_dir holds
    the tools' savings.jsonl folders (else tessera and cctao under ~/.local/state and ccwuji under $XDG_STATE_HOME, or
    ~/.local/state when that is unset, empty or relative); their last seven days, placed under every manifest's team whatever names shows and read at most every 30 s, are
    "savings" (no key when none of the lines the deck reads, those with a non-empty `session`, fall in those days). A loaded team whose land folder (the manifest's
    worktree_root, else ~/devlop/team-<stem>, + land) is a folder gets "landing" (add_landing). A leading ~ in any
    folder given, or in $CLAUDE_METRICS_DIR, $CODETEAM_QUEUE_DIR or $CODETEAM_QUEUE_CONF, is the user's home."""
    started = time.monotonic()
    now = time.time() if now is None else now
    cache = cache or Cache()
    cache.clock = now
    errors = []
    manifests = team_manifests(teams_dir)
    pool = ThreadPoolExecutor(max_workers=6)
    try:
        ctx = SimpleNamespace(
            now=now, cache=cache, herdr=herdr, views={}, errors=errors, pool=pool, alive=None,
            projects=Path(projects_dir or Path.home() / ".claude" / "projects").expanduser(), project_dirs=None,
            tasks=Path(tasks_dir or Path.home() / ".claude" / "tasks").expanduser(),
            metrics=Path(metrics_dir or os.environ.get("CLAUDE_METRICS_DIR") or Path.home() / "devlop"
                         / "ddfactory" / "control" / "gauntlet" / "statusline").expanduser(),
            queue_dirs=partial(queue_dirs, queue_dir, manifests, home=CT_HOME),
            queue_conf=queue_conf or os.environ.get("CODETEAM_QUEUE_CONF"))
        ps_job = pool.submit(_read_ps, ps_text, lsof_text) if ps_text is not None else \
            ctx.cache.every("ps", now, 5, lambda: pool.submit(_read_ps, None))
        volume_job = cache.job("volume", lambda: pool.submit(_free_gb, Path.home()))
        _start_herdr(ctx, DEFAULT_HERDR_SESSION)
        teams = [_team_row(ctx, p) for p in manifests if not names or p.stem in names]
        state = Path(state_dir).expanduser() if state_dir else None
        days = ctx.cache.every("savings", now, 30, lambda: savings_by_day(read_savings(state), savings_teams(
            manifests, teams, lambda p: _load_team(ctx.cache, p)[0]), now))
        ps, ps_error = _bounded(ps_job, PS_WAIT_S, "ps", errors) or (None, None)
        if ps_error:
            errors.append(ps_error)
        ctx.alive = None if ps is None else set(ps)
        add_landing(ctx, teams, ps, now)
        snap = {"version": 1, "at": now, "took_s": 0.0, "errors": errors,
                "volume": {"free_gb": _bounded(volume_job, VOLUME_WAIT_S, "volume", errors)},
                "teams": teams, "builds": _builds(ctx, teams, ps), "alerts": []}
        if days:
            snap["savings"] = days
    finally:
        pool.shutdown(wait=False)
    cache.prune(now)
    snap["took_s"] = round(time.monotonic() - started, 3)
    return model.derive(snap, now, thresholds)


__all__ = ["Cache", "collect"]
