"""findings: the patrol lines for a v2 team."""
import time
from pathlib import Path

from .. import patrol as _patrol
from ..patrol_landing import patrol_landing
from ..patrol_stalled_waits import patrol_stalled_waits


def findings(team, status, st, store, now=None):
    """The patrol lines for a v2 team. status: key -> herdr state; st: the loop's state per session. A lane the user
    holds (team/held/<lane>, read each round, D580) gets no lane line, and its work orders count neither as stalled
    nor as the team's open work. On a team with land/wo, its open work-order records are read once a round and given
    to every lane's lines, to the stalled check (D590) and to the stalled-wait check; a failed read gives none. Live
    leads (the processes inside each worktree) are read fresh each round.

    Each check is read off the package at call time (`_patrol.<check>`), so a patch of codeteam2.patrol's name
    reaches it: test_team_idle_patrol.py patches stalled_work_orders and team_idle, test_patrol_stalled_waits.py
    those two and waiting_reviews, work_order_records, lane_lines and patrol_squash_held,
    integration/test_patrol_queue_refusals_findings.py queue_refusals, and it runs unanswered_requests unpatched
    (test_findings_unanswered_requests_skip_held_and_display_name_reply).
    running_lands is read the same way, in patrol_landing."""
    from ..team import v1
    v1._CWDS = None        # v1 caches its lsof listing per process and the loop lives for days: one listing a round
    now = now or time.time()
    t, tj = team.t, team.team_json()
    pending = {}
    # waiting mail neither ride-along nor broadcast: queued, it starts an absent session (runtime_tick, plan); held
    # or behind a no-turn episode it does not, but its lane stays absent, so it counts too
    wake_mail = {}
    for m in store.pending(held=True):
        pending[m["target"]] = pending.get(m["target"], 0) + 1
        if not m["ride"] and m["note"] != "broadcast":
            wake_mail.setdefault(m["target"], []).append(m["ts"])
    idle_min = v1.PATROL_IDLE_MIN
    held = frozenset(n for n in tj["lanes"] if team.held(n))
    flags = []
    records = []
    try:
        if (t.root / "land" / "wo").is_dir():
            records = _patrol.work_order_records(t.root / "land")
    except Exception:      # a patrol never fails on one check
        pass
    landing = patrol_landing(t, team.manifest)
    for n, r in sorted(tj["lanes"].items()):
        if n in held:
            continue
        flags += _patrol.lane_lines(t, n, r, status, st, pending, now, idle_min, records=records,
                                    wake_mail=wake_mail)
    for n, r in sorted(tj["lanes"].items()):
        if n in held:
            continue
        try:
            flags += _unanswered(team, store, n, r, status, st, records, now, idle_min)
        except Exception:  # a patrol never fails on one check
            pass
    try:
        if (t.root / "land" / "wo").is_dir():
            flags += _patrol.stalled_work_orders(t.root / "land", status, st, pending, now, idle_min,
                                                 landing=landing, lab=bool(getattr(t, "lab", False)),
                                                 held=held, records=records)
    except Exception:      # a patrol never fails on one check
        pass
    flags += patrol_stalled_waits(t, tj["lanes"], records, held, landing, now)
    try:
        flags += _patrol.waiting_reviews(t.root / "land", now)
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
        el, er, um, *_ = v1.branch_leftovers(t, tj)
        if el or er or um:
            flags.append(f"BRANCHES: {len(el)} here and {len(er)} on GitHub outside the rule, {len(um)} not mirrored "
                         f"(codeteam branch-audit lists them): " + ", ".join((el + er + um)[:6]))
    except Exception:      # the branch audit needs git and the network; a patrol never fails on it
        pass
    return flags


def _unanswered(team, store, n, r, status, st, records, now, idle_min) -> list[str]:
    """Lane n's NOT TAKEN UP line. The store keeps a sender as typed (the session's key, display or agent name,
    sender_refusal) and compares it exactly, and recent(target=x) matches target or sender, so the rows are fetched
    under each name the lane sends as and its lower-case form, joined by id; another case variant is not seen. Work
    is a ledger row or an open work-order record of the lane whose tree exists, queued or held included."""
    from ..team import v1
    s = team.session(n)
    names = {n} | ({s.display, s.agent} if s else set())
    rows = {m["id"]: m for x in names | {x.lower() for x in names} for m in store.recent(target=x, limit=200)}
    has_work = bool(v1.lane_work(team.t, n, r, now)[0]) \
        or any(rec["zone"] == n and Path(rec["tree"]).is_dir() for rec in records)
    return _patrol.unanswered_requests(n, names, list(rows.values()), status.get(n, "absent"),
                                       st.get(n, {}).get("state_since"), has_work, now, idle_min)
