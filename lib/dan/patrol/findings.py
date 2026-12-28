"""findings: the patrol lines for a v2 team."""
from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from dan.lists.reports import exception_lines
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.manifest.integration_branch import integration_branch
from dan.manifest.landing import landing_branch
from dan.manifest.mirror_on import mirror_on
from dan.model.mail import FLAG_NO_WAKE
from dan.model.patrol import PATROL_IDLE_MIN, branch_lines
from dan.model.text_without_credentials import text_without_credentials
from dan.patrol.patrol_landing import patrol_landing
from dan.patrol.patrol_stalled_waits import patrol_stalled_waits
from dan.policy.lane_session import lane_session
from dan.policy.read_budget import ReadBudget
from dan.policy.unanswered_requests import DAY_S, unanswered_requests
from dan.team.entries import directory

from .covered_tree import covered_tree
from .judge_lanes import judge_lanes
from .ledgered_trees import ledgered_trees
from .open_prompts import open_prompts
from .parked_lines import parked_lines
from .patrol_round import patrol_round
from .patrol_squash_held import patrol_squash_held
from .queue_refusals import queue_refusals
from .request_age_lines import request_age_lines
from .retired_work_orders import retired_work_orders
from .save_push_on import save_push_on
from .staged_trees import staged_trees
from .stalled_work_orders import stalled_work_orders
from .team_idle import team_idle
from .waiting_reviews import waiting_reviews
from .work_order_records import work_order_records

if TYPE_CHECKING:
    from dan.ports.mailstore import MailStore
    from dan.ports.patrol import PatrolPorts


@patrol_round
def findings(ports: PatrolPorts, team, status, st, store: MailStore, now=None, log=None,
             reads=None, *, judged: dict, charged: set[str]) -> list[str] | None:
    """The patrol lines for a v2 team. status: key -> herdr state; st: the loop's state per session. A lane the user
    holds (team/held/<lane>, read each round) gets no lane line, and its work orders count neither as stalled
    nor as the team's open work. On a team with land/wo, its open work-order records are read once a round and given
    to every lane's lines, to the stalled check (with the trees the lanes' ledgers stage as waiting,
    staged_trees) and to the stalled-wait check; a failed read gives none. The stalled-wait check also gets st, whose
    records show each lane's leads, and log, the loop's log, for the line it writes when it fails. While the landing
    list is unknown (patrol_landing) neither check gives a line. Who is inside each
    worktree (one lsof listing) is read fresh each round. The orchestrator's names and rows and the last day's base
    and landing branch commits are read once a round for every lane's NOT TAKEN UP check; a failed read gives none.

    The held-on-purpose list rides along once a day, using the timestamp in team.dir/parked.json.
    A team with `[v2] status_lists` on adds its task lists' "LISTS: " exception lines (lists/exception_lines.py);
    they ride along once when first seen and never wake (patrol_wakes). reads: kept by the loop; it holds lead_state's
    cache and the tick's ReadBudget. Each lane is charged once per round for its session's helper transcript bytes
    (lane_read_cost). A deferred round returns None before its other checks or the parked stamp.
    On retry, completed lead judgments carry over, and lane lines carry over while status, pending count and wake
    mail timestamps match. Completion or failure clears both sets of judgments."""
    ports.ledger.begin_round()
    deferred = ReadBudget.deferred(reads)
    now = now or ports.clock.now()
    t, tj = ports.ledger.patrol_team(team), team.team_json()
    pending = {}
    wake_mail = {}
    for m in store.pending(held=True):
        if not m["ride"] and not m["flags"] & FLAG_NO_WAKE:
            pending[m["target"]] = pending.get(m["target"], 0) + 1
            wake_mail.setdefault(m["target"], []).append(m["ts"])
    idle_min = PATROL_IDLE_MIN
    held = frozenset(n for n in tj["lanes"] if team.held(n))
    records = []
    retired = frozenset()
    try:
        if directory(ports.files, t.root / "land" / "wo"):
            records = work_order_records(ports.files, t.root / "land")
            retired = retired_work_orders(ports.files, t.root / "land")
    except Exception:
        pass
    flags = judge_lanes(ports, t, tj["lanes"], held, status, st, pending, wake_mail, now, idle_min,
                        records, retired, reads, judged, charged)
    if flags is None:
        return None
    update_state = getattr(team, "update_state", None)
    landing = patrol_landing(ports, t, team.manifest, meta=st.setdefault("_patrol", {}),
                             save=update_state and (lambda fields: update_state("_patrol", fields)), log=log)
    ledgered = ledgered_trees(ports, t, tj["lanes"])
    covered = partial(covered_tree, ports, ledgered=ledgered)
    orc = _orchestrator(team, store)
    commits = _commits(ports, t, now)
    for n, r in sorted(tj["lanes"].items()):
        if n in held:
            continue
        try:
            flags += _unanswered(ports, team, store, n, r, status, st, records, now, idle_min, orc, commits,
                                 covered)
        except Exception:
            pass
    try:
        if directory(ports.files, t.root / "land" / "wo"):
            flags += stalled_work_orders(ports, t.root / "land", status, st, pending, now, idle_min,
                                                 landing=landing, held=held, records=records,
                                                 staged=staged_trees(ports, t, tj["lanes"], held),
                                                 ledgered=ledgered)
    except Exception:
        pass
    flags += patrol_stalled_waits(ports, t, tj["lanes"], records, held, landing, now, st, log=log, reads=reads)
    flags += request_age_lines(ports.files, t.root / "land", records, st, now, held, reads=reads)
    try:
        flags += waiting_reviews(ports.files, t.root / "land", now, team.manifest)
    except Exception:
        pass
    try:
        flags += open_prompts(team, status, st, now)
    except Exception:
        pass
    try:
        flags += queue_refusals(ports.files, t.root / "land", now)
    except Exception:
        pass
    try:
        if directory(ports.files, t.root / "land" / "wo") and not getattr(team, "halted", lambda: False)() \
                and not ports.files.exists(team.dir / "down"):
            timed = frozenset(
                k for k, a in (getattr(getattr(team, "data", None), "assistants", None) or {}).items()
                if "timed_wake_min" in a
            )
            line = team_idle(ports.files, status, st, now, t.root / "land", held=held, timed=timed,
                             covered=covered)
            if line:
                flags.append(line)
    except Exception:
        pass
    flags += patrol_squash_held(ports.files, t, now)
    try:
        flags += exception_lines(team, now)
    except Exception:
        pass
    try:
        left = ports.ledger.branch_leftovers(t, tj)
        heads_remote, reason = checkpoint_remote_reason(t.m)
        flags += branch_lines(left, heads_remote="none" if reason else heads_remote,
                              mirror_remote=t.m.get("mirror_remote"),
                              mirror_on=mirror_on(t.m, save_push=save_push_on(team)),
                              lane_prefix=t.m.get("lane_branch_prefix", "lane/"),
                              integration=integration_branch(t.m))
    except Exception as e:
        scrubbed = ": ".join(text_without_credentials(part) for part in str(e).split(": "))
        flags.append(f"branch audit skipped ({type(e).__name__}: {scrubbed})")
    if ReadBudget.deferred(reads) > deferred:
        return None
    try:
        flags += parked_lines(ports.files, ports.clock, team.dir, records, now, covered=covered)
    except Exception:
        pass
    return flags


def _unanswered(ports, team, store, n, r, status, st, records, now, idle_min, orc, commits, covered) -> list[str]:
    """Lane n's NOT TAKEN UP line. sender_refusal lets a session send as its key, display or agent name, or its
    display name in any case; the store keeps the sender as typed, and recent(target=x) matches target exactly or
    sender in any case, so the rows are fetched under each name the lane sends as, joined by id, and the
    orchestrator's rows (orc: its names and rows, from _orchestrator) are joined to them by id. Work is a ledger
    row or an open work-order record of the lane whose tree exists, queued or held included. commits: the pass's
    base and landing branch commits, from _commits. covered: record -> whether its tree is no work."""
    s = team.session(n)
    names = {n} | ({s.display, s.agent} if s else set())
    orc_names, orc_rows = orc
    rows = {**orc_rows, **{m["id"]: m for x in names for m in store.recent(target=x, limit=200)}}
    has_work = ports.ledger.has_rows(ports.ledger.patrol_team(team), n, r, now, lane_session(st, n)) \
        or any(rec["zone"] == n and directory(ports.files, Path(rec["tree"]))
               and (rec.get("queued") or rec.get("held") or not covered(rec)) for rec in records)
    return unanswered_requests(n, names, list(rows.values()), status.get(n, "absent"),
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


def _commits(ports, t, now) -> tuple:
    """The last day's commits on the team's base and landing branches, as (epoch seconds, full message), read once a
    pass through the Git history port; a failed read gives none. The read touches t.repo, t.base and t.m inside the
    try, so a team without them gives none too."""
    try:
        rows = ports.session_git.log(str(t.repo), (t.base, landing_branch(t)),
                                     since=int(now - DAY_S), ignore_missing=True)
        return tuple((row.timestamp, row.message) for row in rows)
    except Exception:      # a patrol never fails on one check
        return ()
