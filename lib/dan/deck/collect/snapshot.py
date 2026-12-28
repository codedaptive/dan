from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.model.errors import ProcessError
from dan.paths.metrics_dir import metrics_dir as default_metrics_dir
from dan.ports.deck import DeckPorts
from dan.team.constants import CT_HOME

from ..model.derive import derive
from ._bounded import _bounded
from ._builds import _builds
from ._free_gb import _free_gb
from ._load_team import _load_team
from ._start_terminals import _start_terminals
from ._team_row import _team_row
from .add_landing import add_landing
from .cache import Cache
from .queue_dirs import queue_dirs
from .read_lsof import read_lsof
from .read_ps import read_ps
from .read_savings import read_savings
from .savings_by_day import savings_by_day
from .savings_teams import savings_teams
from .team_manifests import team_manifests
from .tool import TOOL

PS_TIMEOUT_S = 10
PS_WAIT_S = 15
VOLUME_WAIT_S = 15


def _home_of(files, user):
    try:
        return files.expanduser("~" + user, strict=True)
    except RuntimeError:
        return None


def _metrics_folder(ports, metrics_dir):
    if metrics_dir:
        return ports.expand(Path(metrics_dir))
    folder = default_metrics_dir(ports.environ, ports.home, partial(_home_of, ports.files))
    return None if str(folder).startswith("~") else folder


def _read_ps(ports, text, lsof_text=None):
    """(read_ps of text, or of a `ps` run when text is None; the error when ps fails, else None)."""
    live = text is None
    if live:
        try:
            argv = ["ps", "-axo", "pid,etime,args"]
            result = ports.proc.run(argv, stdin=None, timeout=PS_TIMEOUT_S)
            if result.returncode:
                return None, f"ps: Command '{argv}' returned non-zero exit status {result.returncode}."
            text = result.text()
        except (OSError, ProcessError) as e:
            return None, f"ps: {e}"
    ps = read_ps(text)
    if live:
        pids = [str(pid) for pid, p in ps.items() if TOOL.search(p["args"])]
        if pids:
            try:
                lsof_text = ports.proc.run(["lsof", "-Fpfn", "-p", ",".join(pids)], stdin=None, timeout=5).text()
            except (OSError, ProcessError):
                return ps, None
    for pid, details in read_lsof(lsof_text or "").items():
        if pid in ps:
            ps[pid].update(details)
    return ps, None


def collect(ports: DeckPorts, names=(), *, teams_dir=None, now=None, ps_text=None, lsof_text=None, queue_dir=None,
            queue_conf=None, metrics_dir=None, projects_dir=None, cache=None, thresholds=None,
            tasks_dir=None, state_dir=None):
    started = ports.clock.monotonic()
    now = ports.clock.now() if now is None else now
    cache = cache or Cache()
    cache.clock = now
    errors = []
    manifests = team_manifests(ports, teams_dir)
    pool = ThreadPoolExecutor(max_workers=6)
    try:
        ctx = SimpleNamespace(
            now=now, cache=cache, views={}, terminal_jobs={}, errors=errors, pool=pool, alive=None,
            projects=ports.expand(Path(projects_dir or ports.home / ".claude" / "projects")), project_dirs=None,
            tasks=ports.expand(Path(tasks_dir or ports.home / ".claude" / "tasks")),
            metrics=_metrics_folder(ports, metrics_dir),
            queue_dirs=partial(queue_dirs, ports, queue_dir, manifests, home=CT_HOME),
            queue_conf=queue_conf or ports.environ.get("CODETEAM_QUEUE_CONF"))
        ps_job = pool.submit(_read_ps, ports, ps_text, lsof_text) if ps_text is not None else \
            ctx.cache.every("ps", now, 5, lambda: pool.submit(_read_ps, ports, None))
        volume_job = cache.job("volume", lambda: pool.submit(_free_gb, ports, ports.home))
        listed = [p for p in manifests if not names or p.stem in names]
        _start_terminals(ports, ctx, listed)
        teams = [_team_row(ports, ctx, p) for p in listed]
        state = ports.expand(Path(state_dir)) if state_dir else None
        days = ctx.cache.every("savings", now, 30, lambda: savings_by_day(read_savings(ports, state), savings_teams(
            manifests, teams, lambda p: _load_team(ports, ctx.cache, p)[0]), now))
        ps, ps_error = _bounded(ps_job, PS_WAIT_S, "ps", errors) or (None, None)
        if ps_error:
            errors.append(ps_error)
        ctx.alive = None if ps is None else set(ps)
        add_landing(ports, ctx, teams, ps, now)
        snap = {"version": 1, "at": now, "took_s": 0.0, "errors": errors,
                "volume": {"free_gb": _bounded(volume_job, VOLUME_WAIT_S, "volume", errors)},
                "teams": teams, "builds": _builds(ports, ctx, teams, ps), "alerts": []}
        if days:
            snap["savings"] = days
    finally:
        pool.shutdown(wait=False)
    cache.prune(now)
    snap["took_s"] = round(ports.clock.monotonic() - started, 3)
    return derive(snap, now, thresholds)


__all__ = ["Cache", "collect"]
