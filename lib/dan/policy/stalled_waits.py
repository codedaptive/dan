"""STALLED WAIT: an open work order others wait for, which has had no lead and no commit for hours.
Pure: patrol_stalled_waits reads the team and passes what it read.
"""
import re
from collections.abc import Callable, Iterable, Mapping

STALLED_WAIT_H = 4

_TOKEN = re.compile(r"[A-Za-z0-9._-]+")

_Q = tuple[bool, float] | None
_Quiet = Callable[[Mapping], _Q]


def _skipped(rec: Mapping) -> bool:
    """The same skips as patrol.stalled_work_orders: the orchestrator's zone, docs and reverts."""
    return rec["zone"] == "orc" or rec["wo"].startswith(("docs-", "revert-"))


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


def _idle(q: _Q, now: float, hours: float) -> bool:
    """A named target's judgement: judged, no lead at work, and last activity `hours` old."""
    return q is not None and not q[0] and now - q[1] >= hours * 3600


def _named_stalled(by_wo: Mapping[str, Mapping], waits: Mapping[str, str], quiet: _Quiet, now: float,
                   hours: float, staged: frozenset) -> dict[str, set[str]]:
    """target wo -> the ledger rows and held records naming it, for each named target that waits on nothing itself
    (staged: its tree is staged; held; or queued), is not skipped and is _idle."""
    waiting = staged | {wo for wo, r in by_wo.items() if r.get("held") or r.get("queued")}
    out: dict[str, set[str]] = {}
    for target, waiters in _named_waits(by_wo, waits).items():
        rec = by_wo[target]
        if target in waiting or _skipped(rec):
            continue
        if _idle(quiet(rec), now, hours):
            out[target] = waiters
    return out


def _line(rec: Mapping, waiters: set[str], hours: float) -> str:
    """The STALLED WAIT line for one target record and the work orders waiting on it."""
    return (f"{rec['zone']}: STALLED WAIT on {rec['wo']}: {', '.join(sorted(waiters))} wait for it, and it has had no "
            f"lead and no commit for over {hours} h ({rec['tree']}). Give it a lead, or tell the work waiting on it "
            "why it waits.")


def stalled_waits(records: Iterable[Mapping], waits: Mapping[str, str], quiet: _Quiet, now: float, *,
                  hours: float = STALLED_WAIT_H, staged: frozenset = frozenset()) -> list[str]:
    """One line per open work order that others wait for (a ledger row in `waits`, or a held record's reason) and that
    has been quiet for `hours`. A target that waits itself (in `staged`, the work orders whose tree a waiting ledger
    row stages; a held or a queued record) is not judged: its own wait is followed instead. A ledger row's name alone
    excuses nothing; `waits` only names targets. quiet(rec) gives (a lead at work, by its own records or, with no lead
    found, someone inside; last activity), or None when not judged; it is called at most once per record. A target is
    stalled when no lead is at work and its last activity is `hours` old. patrol.record reports the line once."""
    by_wo = {r["wo"]: r for r in records}
    found = _named_stalled(by_wo, waits, quiet, now, hours, staged)
    return [_line(by_wo[target], found[target], hours) for target in sorted(found)]
