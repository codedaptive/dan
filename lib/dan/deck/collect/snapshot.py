from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.model.errors import ProcessError
from dan.paths.env_name import env_name
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.deck import DeckPorts
from dan.team.constants import CT_HOME

from ..model.derive import derive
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
from .read_savings import read_savings
from .savings_by_day import savings_by_day
from .savings_teams import savings_teams
from .team_manifests import team_manifests
from .tool import TOOL

DEFAULT_HERDR_SESSION = NEW_STORED.session
PS_TIMEOUT_S = 10
PS_WAIT_S = 15
VOLUME_WAIT_S = 15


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


def collect(ports: DeckPorts, names=(), *, teams_dir=None, now=None, herdr=None, ps_text=None, lsof_text=None, queue_dir=None,
            queue_conf=None, metrics_dir=None, projects_dir=None, cache=None, thresholds=None,
            tasks_dir=None, state_dir=None):
    """One snapshot of the named teams (all of team_manifests(teams_dir) when none are named) with model.derive's flags and
    alerts. Every directory defaults to the live one; tests over a fixture pass their own. "volume"
    holds the free GiB of the volume holding the home folder, read once per pass. ps (when its 5 s interval is due), and the pane and agent lists of the default herdr session
    (or of `herdr` when given), run in threads while the teams load; a team in another session fetches its own.
    queue_dir is the build queue folder, or a list of them (else $CCDAN_QUEUE_DIR, one folder or several joined by
    os.pathsep, else run/queue under CT_HOME and then under each manifest's repo: queue_dirs); queue_conf configures
    the first folder (else $CCDAN_QUEUE_CONF), and every other folder reads queue.toml in its own parent. Each
    runner's state is read from queue-runner.json in its folder's parent. builds["queues"] holds, in folder order,
    each folder that holds a job or has a live runner, labelled with its checkout's name; a folder that is missing,
    or empty with no live runner, is left out. tasks_dir is Claude Code's task lists folder (else ~/.claude/tasks), read for each team's milestone list (not for task_lists, which loop's functions find themselves). state_dir holds
    the tools' savings.jsonl folders (else tessera and cctao under ~/.local/state and ccwuji under $XDG_STATE_HOME, or
    ~/.local/state when that is unset, empty or relative); their last seven days, placed under every manifest's team whatever names shows and read at most every 30 s, are
    "savings" (no key when none of the lines the deck reads, those with a non-empty `session`, fall in those days). A loaded team whose land folder (the manifest's
    worktree_root, else ~/devlop/team-<stem>, + land) is a folder gets "landing" (add_landing). A leading ~ in any
    folder given, or in $CLAUDE_METRICS_DIR, $CCDAN_QUEUE_DIR or $CCDAN_QUEUE_CONF, is the user's home."""
    started = ports.clock.monotonic()
    now = ports.clock.now() if now is None else now
    cache = cache or Cache()
    cache.clock = now
    errors = []
    manifests = team_manifests(ports, teams_dir)
    pool = ThreadPoolExecutor(max_workers=6)
    try:
        ctx = SimpleNamespace(
            now=now, cache=cache, herdr=herdr, views={}, errors=errors, pool=pool, alive=None,
            projects=ports.expand(Path(projects_dir or ports.home / ".claude" / "projects")), project_dirs=None,
            tasks=ports.expand(Path(tasks_dir or ports.home / ".claude" / "tasks")),
            metrics=ports.expand(Path(metrics_dir or ports.environ.get("CLAUDE_METRICS_DIR") or ports.home / "devlop"
                         / "ddfactory" / "control" / "gauntlet" / "statusline")),
            queue_dirs=partial(queue_dirs, ports, queue_dir, manifests, home=CT_HOME),
            queue_conf=queue_conf or ports.environ.get(env_name("CODETEAM_QUEUE_CONF")))
        ps_job = pool.submit(_read_ps, ports, ps_text, lsof_text) if ps_text is not None else \
            ctx.cache.every("ps", now, 5, lambda: pool.submit(_read_ps, ports, None))
        volume_job = cache.job("volume", lambda: pool.submit(_free_gb, ports, ports.home))
        _start_herdr(ports, ctx, DEFAULT_HERDR_SESSION)
        teams = [_team_row(ports, ctx, p) for p in manifests if not names or p.stem in names]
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
