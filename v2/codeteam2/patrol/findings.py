"""findings: the patrol lines for a v2 team."""
import time
from pathlib import Path

from .. import patrol as _patrol
from ..lane_session import lane_session
from codeteam2.reports import exception_lines
from ..patrol_landing import patrol_landing
from ..patrol_stalled_waits import patrol_stalled_waits
from ..store import FLAG_NO_WAKE
from .unanswered_requests import DAY_S


def findings(team, status, st, store, now=None, log=None):
    """The patrol lines for a v2 team. status: key -> herdr state; st: the loop's state per session. A lane the user
    holds (team/held/<lane>, read each round) gets no lane line, and its work orders count neither as stalled
    nor as the team's open work. On a team with land/wo, its open work-order records are read once a round and given
    to every lane's lines, to the stalled check (with the trees the lanes' ledgers stage as waiting,
    staged_trees) and to the stalled-wait check; a failed read gives none. The stalled-wait check also gets st, whose
    records show each lane's leads, and log, the loop's log, for the line it writes when it fails. Who is inside each
    worktree (one lsof listing) is read fresh each round. The orchestrator's names and rows and the last day's base
    and landing branch commits are read once a round for every lane's NOT TAKEN UP check; a failed read gives none.

    Each check is read off the package at call time (`_patrol.<check>`; running_lands too, in patrol_landing), so a
    patch of codeteam2.patrol's name reaches it: test_team_idle_patrol.py patches stalled_work_orders and team_idle,
    test_patrol_stalled_waits.py those two and waiting_reviews, work_order_records, lane_lines and patrol_squash_held,
    integration/test_patrol_queue_refusals_findings.py queue_refusals (and runs unanswered_requests unpatched).

    A team with `[v2] status_lists` on adds its task lists' "LISTS: " exception lines (lists/exception_lines.py);
    they ride along once when first seen and never wake (patrol_wakes)."""
    from codeteam2.program import v1
    v1._CWDS = None        # v1 caches its lsof listing per process and the loop lives for days: one listing a round
    now = now or time.time()
    t, tj = team.t, team.team_json()
    pending = {}
    # per key, pending counts and wake_mail lists the store ts of waiting mail neither ride-along nor FLAG_NO_WAKE:
    # queued it starts an absent session (runtime_tick, plan); held or behind a no-turn episode it does not, yet counts
    wake_mail = {}
    for m in store.pending(held=True):
        if not m["ride"] and not m["flags"] & FLAG_NO_WAKE:
            pending[m["target"]] = pending.get(m["target"], 0) + 1
            wake_mail.setdefault(m["target"], []).append(m["ts"])
    idle_min = v1.PATROL_IDLE_MIN
    held = frozenset(n for n in tj["lanes"] if team.held(n))
    flags = []
    records = []
    retired = frozenset()
    try:
        if (t.root / "land" / "wo").is_dir():
            records = _patrol.work_order_records(t.root / "land")
            retired = _patrol.retired_work_orders(t.root / "land")
    except Exception:
        pass
    landing = patrol_landing(t, team.manifest)
    for n, r in sorted(tj["lanes"].items()):
        if n in held:
            continue
        flags += _patrol.lane_lines(t, n, r, status, st, pending, now, idle_min, records=records,
                                    wake_mail=wake_mail, retired=retired)
    orc = _orchestrator(team, store)
    commits = _commits(t, now)
    for n, r in sorted(tj["lanes"].items()):
        if n in held:
            continue
        try:
            flags += _unanswered(team, store, n, r, status, st, records, now, idle_min, orc, commits)
        except Exception:  # a patrol never fails on one check
            pass
    try:
        if (t.root / "land" / "wo").is_dir():
            flags += _patrol.stalled_work_orders(t.root / "land", status, st, pending, now, idle_min,
                                                 landing=landing, held=held, records=records,
                                                 staged=_patrol.staged_trees(v1, t, tj["lanes"], held))
    except Exception:      # a patrol never fails on one check
        pass
    flags += patrol_stalled_waits(t, tj["lanes"], records, held, landing, now, st, log=log)
    try:
        flags += _patrol.waiting_reviews(t.root / "land", now, team.manifest)
    except Exception:      # a patrol never fails on one check
        pass
    try:
        flags += _patrol.queue_refusals(t.root / "land", now)
    except Exception:      # a patrol never fails on one check
        pass
    try:
        # A halted or ending team is idle on purpose (team/HALTED, `codeteam2 down`).
        if (t.root / "land" / "wo").is_dir() and not getattr(team, "halted", lambda: False)() \
                and not (team.dir / "down").exists():
            line = _patrol.team_idle(status, st, now, t.root / "land", held=held)
            if line:
                flags.append(line)
    except Exception:      # a patrol never fails on one check
        pass
    flags += _patrol.patrol_squash_held(t, now)
    try:
        flags += exception_lines(team, now)
    except Exception:      # a patrol never fails on one check
        pass
    try:
        el, er, um, *_ = v1.branch_leftovers(t, tj)
        if el or er or um:
            flags.append(f"BRANCHES: {len(el)} here and {len(er)} on GitHub outside the rule, {len(um)} not mirrored "
                         f"(codeteam branch-audit lists them): " + ", ".join((el + er + um)[:6]))
    except Exception as e:
        flags.append(f"branch audit skipped ({type(e).__name__}: {e})")
    return flags


def _unanswered(team, store, n, r, status, st, records, now, idle_min, orc, commits) -> list[str]:
    """Lane n's NOT TAKEN UP line. sender_refusal lets a session send as its key, display or agent name, or its
    display name in any case; the store keeps the sender as typed, and recent(target=x) matches target exactly or
    sender in any case, so the rows are fetched under each name the lane sends as, joined by id, and the
    orchestrator's rows (orc: its names and rows, from _orchestrator) are joined to them by id. Work is a ledger
    row or an open work-order record of the lane whose tree exists, queued or held included. commits: the pass's
    base and landing branch commits, from _commits."""
    from codeteam2.program import v1
    s = team.session(n)
    names = {n} | ({s.display, s.agent} if s else set())
    orc_names, orc_rows = orc
    rows = {**orc_rows, **{m["id"]: m for x in names for m in store.recent(target=x, limit=200)}}
    has_work = bool(v1.lane_work(team.t, n, r, now, lane_session(st, n))[0]) \
        or any(rec["zone"] == n and Path(rec["tree"]).is_dir() for rec in records)
    return _patrol.unanswered_requests(n, names, list(rows.values()), status.get(n, "absent"),
                                       st.get(n, {}).get("state_since"), has_work, now, idle_min,
                                       orc_names=orc_names, commits=commits)


def _orchestrator(team, store) -> tuple[frozenset, dict]:
    """The names the orchestrator sends as and its recent rows by id, read once a pass; a team or store that cannot
    answer gives none."""
    try:
        s = team.session("orc")
        names = frozenset({"orc"} | ({s.display, s.agent} if s else set()))
        return names, {m["id"]: m for x in names for m in store.recent(target=x, limit=1000)}
    except Exception:      # a patrol never fails on one check
        return frozenset(), {}


def _commits(t, now) -> tuple:
    """The last day's commits on the team's base and landing branches, as (epoch seconds, full message), read once a
    pass with v1's git; a failed read gives none. The read touches t.repo, t.base and t.m inside the
    try, so a team without them gives none too."""
    from codeteam2.program import v1
    try:
        out = v1.git(t.repo, "log", "--ignore-missing", f"--since=@{int(now - DAY_S)}", "--format=%ct%x1f%B%x1e",
                     t.base, v1.landing_branch(t), check=False)
        if out.returncode:
            return ()
        return tuple((int(ts), msg) for ts, msg in
                     (rec.split("\x1f", 1) for rec in out.stdout.split("\x1e") if rec.strip()))
    except Exception:      # a patrol never fails on one check
        return ()
