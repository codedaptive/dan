"""BUILDS body rows laid out against a body width."""
import math

from ..build_shown import build_shown
from ..class_chips import class_chips
from ..job_strip import job_strip
from ..teams_chips import teams_chips
from ._bar import _bar
from ._c import _c
from ._clip import _clip
from ._clock import _clock
from ._dicts import _dicts
from ._disk import PATH_CAP
from ._dur import _dur
from ._ease import _ease
from ._fit import _fit
from ._g import _g
from ._len import _len
from ._listed import _listed
from ._mapping import _mapping
from ._num import _num
from ._queue_jobs import _queue_jobs
from ._tag import _tag
from ._tail import _tail
from ._timer import _timer

# Name caps fit this queued-job example's required fields into the dock's 49-cell body:
# `#21 ` + team 8 + ` · ` + session 10 + `  held warm` + `  wait 23h59m` = 49. A job's worktree tail is optional
# and gets the same 10 as the session, so a wider box shows it before a narrow one shows nothing.
TEAM_CAP, SESSION_CAP, JOB_TAIL_CAP = 8, 10, 10


def _cap(text, n):
    text = str(text)
    return text if len(text) <= n else text[:n - 1] + "…"


def _runner_part(runner, motion):
    if runner.get("state") != "live":
        beat = f" (last beat {_dur(runner.get('beat_age_s'))} ago)" if runner.get("state") == "stale" else ""
        return _c(f"no live runner{beat}", "amber")
    used, budget, swap = _num(runner.get("used")), _num(runner.get("budget")), _num(runner.get("swap"))
    count = _c(f" {_g(math.floor(used + 0.5) if used is not None else None)}/{_g(budget)}", "bold")
    row = (_c("budget ", "dim") + _bar(used, budget, 6, "green", _ease(motion, "builds:budget"))
           + (_tag(count, _ease(motion, "builds:budget:n")) if used is not None else count) + _c("   swap ", "dim"))
    if swap is None:
        return row + _c("?", "amber")
    return (row + _bar(swap, 1, 5, "salmon" if runner.get("swap_hold") is True else "green", _ease(motion, "builds:swap"))
            + _tag(_c(f" {swap * 100:.0f}%", "dim"), _ease(motion, "builds:swap:n")))


def _job_name(job):
    return f"{_cap(job.get('team') or '?', TEAM_CAP)} · {_cap(job.get('session') or '?', SESSION_CAP)}"


def _running_row(job, body):
    # Identity, trouble and the timer are required; kind, then cost, then the worktree are kept while they fit.
    cost = _num(job.get("cost"))
    return _fit([(_c("● ", "green") + _c(_job_name(job)), 0),
                 (_c("  pid gone", "salmon") if job.get("pid_alive") is False else [], 0),
                 (_c(f"  {_timer(job.get('running_s'))}", "dim"), 0), (_c(f"  {job.get('kind') or '?'}", "dim"), 1),
                 (_c(f"  cost {'?' if cost is None else f'{cost:.1f}'}", "dim"), 2),
                 (_c(f"  {_tail(job.get('worktree'), JOB_TAIL_CAP)}", "dim"), 3)], body)


def _queued_row(job, body):
    # The hold sits beside the identity it holds back; the estimated start, then the worktree, are kept while they fit.
    return _fit([(_c(f"#{_g(job.get('position'))} {_job_name(job)}", "dim"), 0),
                 (_c(f"  held {job.get('hold')}", "amber") if job.get("hold") else [], 0),
                 (_c(f"  wait {_dur(job.get('waiting_s'))}", "dim"), 0),
                 (_c(f"  start {_clock(job.get('estimated_start'))}", "dim"), 1),
                 (_c(f"  {_tail(job.get('worktree'), JOB_TAIL_CAP)}", "dim"), 2)], body)


def _class_rows(classes):
    rows = []
    for c in classes:
        waits = _mapping(c.get("waits"))
        if (_num(waits.get("n")) or 0) > 0:
            rows.append(_c(f"waits {_g(waits.get('window_h'))}h · {c.get('class') or '?'} · {_g(waits.get('n'))} · "
                           f"med {_dur(waits.get('median_s'))} · max {_dur(waits.get('max_s'))}", "dim"))
    return rows


def _build_rows(builds, body, motion=False):
    """BUILDS body rows laid out against body cells: the job strip, the counts, the runner, the teams row (a live
    runner with per-team counts only), the class chips, the running and queued jobs, the waits and the warms. []
    unless running or queued jobs, waits, a live runner or warms exist."""
    builds = _mapping(builds)
    queue = _mapping(builds.get("queue"))
    runner = _mapping(queue.get("runner"))
    classes, running, queued = _queue_jobs(queue)
    warms = _dicts(builds.get("warms"))
    waits = _class_rows(classes)
    if not build_shown(running, queued, waits, runner, warms):
        return []
    strip = job_strip(len(running), len(queued), motion)
    teams = teams_chips(runner)
    rows = [_clip(strip, body) if body < _len(strip) else strip,
            _c(f"■ {len(running)} running", "green") + _c(f"   ■ {len(queued)} queued", "dim"),
            _runner_part(runner, motion), *([_listed(teams, body, "  ")] if teams else []),
            _listed(class_chips(classes, _g, _dicts), body, "  ")]
    rows += [_running_row(j, body) for j in sorted(running, key=lambda j: -(_num(j.get("running_s")) or 0))]
    rows += [_queued_row(j, body) for j in queued]
    rows += waits
    rows += [_c(f"warm {w.get('state') or '?'} {_dur(w.get('elapsed_s'))} {_tail(w.get('worktree'), PATH_CAP)}", "dim")
             for w in warms]
    return rows
