"""The patrol's STALLED WAIT check: reads the lane ledgers, the Stage 3 review rows and each target's tree, takes
the open work-order records the patrol already read, and gives stalled_waits what it has, under the patrol's rule
that one check never fails the patrol.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from dan.manifest.landing import landing as is_landing
from dan.model.patrol import WAIT_STAGE
from dan.patrol.lead_state import at_work, lead_state
from dan.patrol.staged_trees import staged_trees
from dan.policy.stalled_waits import stalled_waits
from dan.team.entries import directory
from dan.timefmt.epoch import iso_epoch

from .ledger_rows import ledger_rows
from .own_work_time import commit_time
from .review_waits import review_rows

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolTeam


def _waits(ports, t: PatrolTeam, lanes: Mapping[str, Any], held: frozenset) -> dict[str, str]:
    """ledger row name -> stage, for the rows of lanes not held whose stage is a WAIT_STAGE word."""
    out = {}
    for n, r in lanes.items():
        if n in held:
            continue
        for name, stage, _ in ledger_rows(ports.files, ports.ledger.ledger_dir(t, n, r) / ".ledger.md"):
            if WAIT_STAGE.match(stage):
                out[name] = stage
    return out


def _set_row(row: Mapping, open_wos: set[str]) -> tuple[list[str], float] | None:
    """One review row's (open members, request time), or None when it names no --with set, its work order is not
    open or its request time is missing or bad."""
    if not row.get("with") or row.get("wo") not in open_wos:
        return None
    try:
        requested = iso_epoch(row["requested"])
    except (KeyError, TypeError, ValueError):
        return None
    return ([m for m in [row["wo"]] + [w.get("wo") for w in row["with"] if isinstance(w, dict)] if m in open_wos],
            requested)


def _sets(files, land: Path, open_wos: set[str]) -> list[tuple[list[str], float, set[str]]]:
    """(open members, newest request time, members that owe rework) per --with set in the review rows whose work
    order is open. A member owes rework when its own review row has state "findings" (codeteam-land marks it so when
    the set is sent back, partner_review_back)."""
    rows = [row for _, row in review_rows(files, land)]
    findings = {row.get("wo") for row in rows if row.get("state") == "findings"}
    newest: dict[frozenset, tuple[list[str], float, set[str]]] = {}
    for row in rows:
        parsed = _set_row(row, open_wos)
        if parsed is None:
            continue
        members, requested = parsed
        key = frozenset(members)
        if key not in newest or newest[key][1] < requested:
            newest[key] = (members, requested, findings & key)
    return list(newest.values())


def _quiet(ports, st: Mapping[str, Mapping],
           reads: dict | None) -> Callable[[Mapping], tuple[bool, float, float | None] | None]:
    """quiet(rec) for stalled_waits: (a lead at work, last activity, last commit or None) of rec's tree, or None when
    the tree is missing. Whether a lead is at work is at_work's answer for the lead its lane session's records show
    for the tree (lead_state), whoever is inside the tree; when those records show no lead, someone inside it."""

    def quiet(rec: Mapping) -> tuple[bool, float, float | None] | None:
        tree = Path(rec["tree"])
        if not directory(ports.files, tree):
            return None
        return (at_work(lead_state(ports.files, st.get(rec["zone"], {}), [tree], reads=reads),
                        lambda: ports.ledger.someone_inside(tree)),
                ports.ledger.last_activity(tree), commit_time(ports.git, tree))

    return quiet


def patrol_stalled_waits(ports, t: PatrolTeam, lanes: Mapping[str, Any], records: Iterable[Mapping], held: frozenset,
                         landing: Iterable[str] | None, now: float, st: Mapping[str, Mapping],
                         log: Callable[[str], None] | None = None, reads: dict | None = None) -> list[str]:
    """stalled_waits' lines for a team that lands with codeteam-land; [] for any other team, or when the check fails
    (then one line to log, when log is given). records: the open work-order records read this round; held: the lanes
    the user holds; landing: work orders a live land names, None when unknown (then []); st: the loop's state per
    session, keyed by lane, whose records show each lane's leads (lead_state). It passes the ledger rows as names, and
    as `staged` the records whose tree a waiting row of their own lane stages (staged_trees). reads: lead_state's."""
    if landing is None:
        return []
    try:
        land = t.root / "land"
        if not directory(ports.files, land / "wo") or not is_landing(t):
            return []
        records = [r for r in records if r["zone"] not in held]
        sets = _sets(ports.files, land, {r["wo"] for r in records})
        trees = staged_trees(ports, t, lanes, held)
        return stalled_waits(records, _waits(ports, t, lanes, held), sets, _quiet(ports, st, reads), now,
                             skip=frozenset(landing), staged=frozenset(r["wo"] for r in records if Path(r["tree"]) in trees))
    except Exception as e:
        if log:
            log(f"patrol stalled waits skipped: {type(e).__name__}: {e}")
        return []
