"""STALLED WAIT: an open work order others wait for, which has had no lead and no commit for hours (moot's Rust-half
--with set, 2026-11-20: member AriaMcpKit had no lead for about 36 h while the others sat "waiting for" it, and
nothing reported it). Pure: patrol_stalled_waits reads the team and passes what it read.
"""
import re
from collections.abc import Callable, Iterable, Mapping

# Twice REVIEW_WAIT_H and four times v1.PATROL_DEAD_MIN: a lead between units or a coordinator's short break never
# trips it, while a target left without a lead is caught the same working day (the moot case ran 36 h).
STALLED_WAIT_H = 4

# lane_work's token pattern. A sentence's trailing "." is stripped ("waits for B." names B). A whole token is
# a candidate name, and it counts when an open work order has it; when its leading "-" parts are wait words, as moot's
# stages write them, those are dropped and each leading run of the rest is a candidate name too
# ("waits-PK-helper-promote" names PK, PK-helper and PK-helper-promote).
# No other part counts, so "Rust-half" names only Rust-half.
_TOKEN = re.compile(r"[A-Za-z0-9._-]+")

# (someone inside the tree, last activity, last commit or None when unknown), or None when not judged at all.
_Q = tuple[bool, float, float | None] | None
_Quiet = Callable[[Mapping], _Q]


def _skipped(rec: Mapping, skip: frozenset) -> bool:
    """The same skips as patrol.stalled_work_orders: a live land, the orchestrator's zone, docs and reverts."""
    return rec["wo"] in skip or rec["zone"] == "orc" or rec["wo"].startswith(("docs-", "revert-"))


def _names(text: str) -> set[str]:
    """Every name a wait text can mean: each whole token without its trailing "."s, and, when the token's leading "-"
    parts are wait words, each leading run of the parts after them ("waits-PK-helper" gives PK and PK-helper)."""
    wait_words = {"blocked", "waits", "waiting", "held", "handed", "accepted", "for"}
    out = set()
    for token in _TOKEN.findall(text):
        whole = token.rstrip(".")
        out.add(whole)
        parts = whole.split("-")
        lead = 0
        while lead < len(parts) and parts[lead].lower() in wait_words:
            lead += 1
        if lead:
            out.update("-".join(parts[lead:k]) for k in range(lead + 1, len(parts) + 1))
    return out


def _named_waits(records: Mapping[str, Mapping], waits: Mapping[str, str]) -> dict[str, set[str]]:
    """target wo -> the ledger rows and held records whose text names it."""
    texts = list(waits.items())
    texts += [(wo, rec["held"].get("because") or "") for wo, rec in records.items() if rec.get("held")]
    out: dict[str, set[str]] = {}
    for waiter, text in texts:
        for target in _names(text):
            if target in records:
                out.setdefault(target, set()).add(waiter)
    return out


def _committed(q: _Q, requested: float) -> bool:
    """A known commit after the request; whether someone is inside the tree does not matter."""
    return q is not None and q[2] is not None and q[2] > requested


def _stalled(q: _Q, requested: float, now: float, hours: float) -> bool:
    """Judged, nobody inside, a known commit no later than the request, and quiet for `hours`."""
    return (q is not None and not q[0] and q[2] is not None and q[2] <= requested
            and now - q[1] >= hours * 3600)


def _set_state(records: Mapping[str, Mapping], members: Iterable[str], requested: float, owing: Iterable[str],
               quiet: _Quiet) -> tuple[list[Mapping], set[str], set[str]]:
    """One --with set's (open member records, members that owe rework, ready members): a member owes when it is open,
    not queued and in `owing`; it is ready when it owes none or has a known commit after the request."""
    open_ = [records[m] for m in members if m in records]
    owes = {r["wo"] for r in open_ if not r.get("queued")} & set(owing)
    ready = {r["wo"] for r in open_ if r["wo"] not in owes or _committed(quiet(r), requested)}
    return open_, owes, ready


def _set_waits(records: Mapping[str, Mapping], sets: Iterable[tuple[Iterable[str], float, Iterable[str]]],
               quiet: _Quiet, now: float, skip: frozenset, hours: float) -> dict[str, set[str]]:
    """target wo -> the ready members of a --with set it belongs to, for each member that owes rework (`owing`), has
    nobody inside and has made no commit since the request. A member is ready when it is queued, owes none (its last
    commit rightly stays before the request) or has a known commit after the request, whether or not someone is
    inside. An owing member whose last commit is unknown (None) is not judged: neither ready nor stalled; one that owes
    none is ready whatever its commit. Its own hold does not excuse a member: in the moot case every member carried a
    hold reason."""
    out: dict[str, set[str]] = {}
    for members, requested, owing in sets:
        open_, owes, ready = _set_state(records, members, requested, owing, quiet)
        if not ready:
            continue
        for rec in open_:
            if rec["wo"] not in owes or _skipped(rec, skip):
                continue
            if _stalled(quiet(rec), requested, now, hours):
                out.setdefault(rec["wo"], set()).update(ready)
    return out


def _idle(q: _Q, now: float, hours: float) -> bool:
    """A named target's judgement: judged, nobody inside, and last activity `hours` old, whatever its commit."""
    return q is not None and not q[0] and now - q[1] >= hours * 3600


def _named_stalled(by_wo: Mapping[str, Mapping], waits: Mapping[str, str], quiet: _Quiet, now: float,
                   skip: frozenset, hours: float, staged: frozenset) -> dict[str, set[str]]:
    """target wo -> the ledger rows and held records naming it, for each named target that waits on nothing itself
    (staged: its tree is staged; held; or queued), is not skipped and is _idle."""
    waiting = staged | {wo for wo, r in by_wo.items() if r.get("held") or r.get("queued")}
    out: dict[str, set[str]] = {}
    for target, waiters in _named_waits(by_wo, waits).items():
        rec = by_wo[target]
        if target in waiting or _skipped(rec, skip):
            continue
        if _idle(quiet(rec), now, hours):
            out[target] = waiters
    return out


def _line(rec: Mapping, waiters: set[str], hours: float) -> str:
    """The STALLED WAIT line for one target record and the work orders waiting on it."""
    return (f"{rec['zone']}: STALLED WAIT on {rec['wo']}: {', '.join(sorted(waiters))} wait for it, and it has had no "
            f"lead and no commit for over {hours} h ({rec['tree']}). Give it a lead, or tell the work waiting on it "
            "why it waits.")


def stalled_waits(records: Iterable[Mapping], waits: Mapping[str, str],
                  sets: Iterable[tuple[Iterable[str], float, Iterable[str]]], quiet: _Quiet, now: float, *,
                  skip: frozenset = frozenset(), hours: float = STALLED_WAIT_H,
                  staged: frozenset = frozenset()) -> list[str]:
    """One line per open work order that others wait for (a ledger row in `waits`, a held record's reason, or the
    ready members of its --with set; `sets` holds (members, requested, the members that owe rework)) and that has
    been quiet for `hours`. A target that waits itself (in `staged`, the work orders whose tree a waiting ledger row
    stages; a held or a queued record) is not judged: its own wait is followed instead (a set member that owes rework
    is judged even when held). A ledger row's name alone excuses nothing; `waits` only names targets. quiet(rec) gives
    (someone inside, last activity, last commit or None when unknown), or None when the record is not judged at all;
    it is called at most once per record. A named target is stalled when nobody is inside and its last activity is
    `hours` old, whatever its commit. The line carries no changing number, so patrol.record reports it once."""
    by_wo = {r["wo"]: r for r in records}
    cache: dict[str, _Q] = {}

    def once(rec: Mapping) -> _Q:
        if rec["wo"] not in cache:
            cache[rec["wo"]] = quiet(rec)
        return cache[rec["wo"]]

    found = _named_stalled(by_wo, waits, once, now, skip, hours, staged)
    for target, waiters in _set_waits(by_wo, sets, once, now, skip, hours).items():
        found.setdefault(target, set()).update(waiters)
    return [_line(by_wo[target], found[target], hours) for target in sorted(found)]
