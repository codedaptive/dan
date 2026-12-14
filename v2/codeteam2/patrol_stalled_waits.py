"""The patrol's STALLED WAIT check: reads the lane ledgers, the Stage 3 review rows and each target's tree, takes
the open work-order records the patrol already read, and gives stalled_waits what it has, under the patrol's rule
that one check never fails the patrol.
"""
import datetime as dt
import json
import subprocess
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, Protocol

from .lead_state import at_work, lead_state
from .staged_trees import staged_trees
from .stalled_waits import stalled_waits


class _Team(Protocol):
    """What this function reads of v1's Team itself; the rest it passes to v1 (bin/codeteam, loaded at runtime by
    codeteam2/program.py, so `v1.Team` cannot be imported for typing)."""

    @property
    def root(self) -> Path: ...


def _read_text(path: Path) -> str:
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def _review_rows(land_dir: Path) -> list[dict]:
    """Each land/reviews/*.json that parses to a dict; an unreadable or bad file is skipped, the rest kept."""
    rows = []
    for f in sorted(Path(land_dir, "reviews").glob("*.json")):
        try:
            row = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _commit_time(tree: Path) -> float | None:
    """The tree's last commit time, or None when git fails or gives an empty or unparsable log: an
    unknown commit must not read as "no commit since the request"."""
    try:
        out = subprocess.run(["git", "-C", str(tree), "log", "-1", "--format=%ct"], capture_output=True,
                             text=True).stdout.strip()
        return float(out)
    except (OSError, ValueError):
        return None


def _waits(v1: Any, t: _Team, lanes: Mapping[str, Any], held: frozenset) -> dict[str, str]:
    """ledger row name -> stage, for the rows of lanes not held whose stage is a WAIT_STAGE word."""
    out = {}
    for n, r in lanes.items():
        if n in held:
            continue
        for line in _read_text(v1.lane_ledger_dir(t, n, r) / ".ledger.md").splitlines():
            parts = [x.strip() for x in line.split("·")]
            if len(parts) == 3 and v1.WAIT_STAGE.match(parts[1]):
                out[parts[0]] = parts[1]
    return out


def _set_row(row: Mapping, open_wos: set[str]) -> tuple[list[str], float] | None:
    """One review row's (open members, request time), or None when it names no --with set, its work order is not
    open or its request time is missing or bad."""
    if not row.get("with") or row.get("wo") not in open_wos:
        return None
    try:
        requested = dt.datetime.fromisoformat(row["requested"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return None
    return ([m for m in [row["wo"]] + [w.get("wo") for w in row["with"] if isinstance(w, dict)] if m in open_wos],
            requested)


def _sets(land: Path, open_wos: set[str]) -> list[tuple[list[str], float, set[str]]]:
    """(open members, newest request time, members that owe rework) per --with set in the review rows whose work
    order is open. A member owes rework when its own review row has state "findings" (codeteam-land marks it so when
    the set is sent back, partner_review_back)."""
    rows = _review_rows(land)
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


def _quiet(v1: Any, st: Mapping[str, Mapping]) -> Callable[[Mapping], tuple[bool, float, float | None] | None]:
    """quiet(rec) for stalled_waits: (a lead at work, last activity, last commit or None) of rec's tree, or None when
    the tree is missing. Whether a lead is at work is at_work's answer for the lead its lane session's records show
    for the tree (lead_state), whoever is inside the tree; when those records show no lead, someone inside it."""

    def quiet(rec: Mapping) -> tuple[bool, float, float | None] | None:
        tree = Path(rec["tree"])
        if not tree.is_dir():
            return None
        # _someone_inside reads its lsof listing once per patrol round: patrol.findings clears v1._CWDS at the start
        # of each round.
        return (at_work(lead_state(st.get(rec["zone"], {}), [tree]), lambda: v1._someone_inside(tree)),
                v1._last_activity(tree), _commit_time(tree))

    return quiet


def patrol_stalled_waits(t: _Team, lanes: Mapping[str, Any], records: Iterable[Mapping], held: frozenset,
                         landing: Iterable[str], now: float, st: Mapping[str, Mapping],
                         log: Callable[[str], None] | None = None) -> list[str]:
    """stalled_waits' lines for a team that lands with codeteam-land; [] for any other team, or when the check fails
    (then one line to log, when log is given). records: the open work-order records read this round; held: the lanes
    the user holds; landing: work orders a live land names; st: the loop's state per session, keyed by lane, whose
    records show each lane's leads (lead_state). It passes the ledger rows as names, and as `staged` the
    records whose tree a waiting row of their own lane stages (staged_trees)."""
    from codeteam2.program import v1
    try:
        land = t.root / "land"
        if not (land / "wo").is_dir() or not v1.landing(t):
            return []
        records = [r for r in records if r["zone"] not in held]
        sets = _sets(land, {r["wo"] for r in records})
        trees = staged_trees(v1, t, lanes, held)
        return stalled_waits(records, _waits(v1, t, lanes, held), sets, _quiet(v1, st), now, skip=frozenset(landing),
                             staged=frozenset(r["wo"] for r in records if Path(r["tree"]) in trees))
    except Exception as e:      # a patrol never fails on one check
        if log:
            log(f"patrol stalled waits skipped: {type(e).__name__}: {e}")
        return []
