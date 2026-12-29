from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial

from dan.landing.features.cut_child import cut_child
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.membership import warn_missing_partners
from dan.landing.moves.locks import file_lock
from dan.landing.shared.commands import CONFLICT, die
from dan.landing.wo_trees.attempt_entry import attempt_entry
from dan.landing.wo_trees.cut import cut_zone
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp

_ORDINARY_ONLY = ("parent", "group", "depends_on", "goal", "done", "paths", "with_", "staff_as_orc")


def cut_attempt(ports: LandingPorts, team: Team, a) -> None:
    """`wo-cut --attempt-of PREDECESSOR [ZONE] SUCCESSOR`: cut the saved successor of a rejected request once, under a
    lock on the predecessor alone. The rejection entry and SUCCESSOR are checked before the lock is made and read again
    under it."""
    predecessor = a.attempt_of
    if any(getattr(a, name, None) for name in _ORDINARY_ONLY):
        die(ports, "wo-cut --attempt-of takes only [ZONE] SUCCESSOR", CONFLICT)
    zone, successor = (a.zone, a.wo) if a.wo else (None, a.zone)
    if successor is None:
        die(ports, f"wo-cut --attempt-of {predecessor}: name its saved SUCCESSOR", CONFLICT)
    _require_ids(ports, predecessor, successor)
    try:
        attempt_entry(ports, team, predecessor, successor)
        with file_lock(ports, team.dir / f"v55-attempt-cut-{predecessor}.lock"):
            _cut(ports, team, predecessor, zone, successor)
    except (JjError, PolicyFault, ValueError) as e:
        die(ports, f"wo-cut --attempt-of {predecessor}: {e} {getattr(e, 'detail', '')}".rstrip(),
            3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)


def _require_ids(ports: LandingPorts, *names: str) -> None:
    """Refuse (bad-id) a work order id that could name a file outside its folder."""
    for name in names:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            refuse_feature(ports, f"wo-cut --attempt-of: bad-id: {name!r}", "bad-id")


def _cut(ports: LandingPorts, team: Team, predecessor: str, zone: str | None, successor: str) -> None:
    entry = attempt_entry(ports, team, predecessor, successor)
    previous = _record(ports, team, predecessor)[0]
    group, done = previous.get("zone"), previous.get("done")
    if not group or not done:
        die(ports, f"wo-cut --attempt-of {predecessor}: {predecessor} has no record holding its zone and how to tell "
                   "it is done")
    if zone not in (None, group):
        die(ports, f"wo-cut --attempt-of {predecessor}: {successor} belongs in zone {group}, not {zone}")
    _complete(ports, team, predecessor, entry, group, done)
    path = team.root / "wo" / group / successor
    if ports.files.exists(path):
        ports.emit(path)
    else:
        ports.emit(f"wo-cut --attempt-of {predecessor}: {successor} was already cut and its folder is gone; "
                   "nothing reopened", file=ports.stderr())


def _complete(ports: LandingPorts, team: Team, predecessor: str, entry, group: str, done: str) -> None:
    """Unless the entry is consumed already, register the successor, make whatever of its folder and record is not
    made yet, then consume the entry. The successor's own record says what is made locally, and a retired one's folder
    is never cut again."""
    if entry.consumed_by:
        return
    successor, intent = entry.outcome.successor, entry.intent
    rec, retired = _record(ports, team, successor)
    correction = {"root": entry.root, "submission_id": entry.submission_id, "successor": successor}
    if rec:
        kept = rec.get("correction") or {}
        if rec.get("attempt_of") != predecessor or not correction.items() <= kept.items():
            die(ports, f"wo-cut --attempt-of {predecessor}: work order {successor} exists and is not this correction")
        correction = kept
    register = partial(_register, ports, entry, group, done, predecessor)
    if retired:
        register(intent.dependencies)
    else:
        fields = {"attempt_of": predecessor, "correction": correction}
        if intent.part:
            fields["part"] = intent.part
        _cut_folder(ports, team, entry, group, done, rec, fields, register)
    ports.rejection_history.consume(entry.root, entry.submission_id, successor=successor, team_root=team.root)


def _record(ports: LandingPorts, team: Team, wo: str) -> tuple[dict, bool]:
    """wo's live record, else its retired one, else {}; and whether it is the retired one."""
    live = team.wo_file(wo)
    retired = not ports.files.exists(live)
    path = live.with_suffix(".retired.json") if retired else live
    if not ports.files.exists(path):
        return {}, False
    return json.loads(ports.files.read_text(path)), retired


def _cut_folder(ports: LandingPorts, team: Team, entry, group: str, done: str, rec: dict, fields: dict,
                register: Callable[[Sequence[str]], None]) -> None:
    """The successor's folder, record and, for a feature child, its place in the feature, unless all are there.
    register runs in every case, for a feature child not yet in its feature only once the feature admits it."""
    intent, successor = entry.intent, entry.outcome.successor
    made = bool(rec) and ports.files.exists(team.root / "wo" / group / successor)
    if made and (not intent.parent or FeatureStore(ports, team).child(successor)):
        register(intent.dependencies)
        return
    if not made:
        cut_zone(ports, team, group, successor, False, bool(rec))
    if intent.parent:
        cut_child(ports, team, group, successor, intent.parent, list(intent.dependencies), None, intent.goal, done,
                  attempt_of=fields["attempt_of"], correction=fields, register=register)
        return
    refuse_existing(ports, FeatureStore(ports, team).read(), successor)
    warn_missing_partners(ports, team, group, [])
    register(intent.dependencies)
    if not rec:
        team.save_wo({"wo": successor, "zone": group, "tree": str(team.root / "wo" / group / successor),
                      "goal": intent.goal, "done": done, **fields})
    wo_cut_folder(ports, team, group, successor, None, None, intent.goal, done, feature=fields)


def _register(ports: LandingPorts, entry, group: str, done: str, predecessor: str,
              depends_on: Sequence[str]) -> None:
    """The successor's ccwko order. One ccwko lacks is cut, whatever the local record says. One it has is kept when it
    is this correction, and raises PolicyFault naming the differing fields when it is not."""
    intent, successor = entry.intent, entry.outcome.successor
    if intent.parent:
        depends_on = list(dict.fromkeys(depends_on))
    found = ports.feature_policy.order(successor, store=ports.promotion_store)
    if found is None:
        ports.feature_policy.cut(
            successor, store=ports.promotion_store, group=group, goal=intent.goal, done_when=done,
            at=stamp(ports.clock.now(), Stamp.UTC), actor=ports.actor, parent=intent.parent,
            depends_on=depends_on, attempt_of=predecessor)
        return
    expected = replace(found, order=successor, group=group, parent=intent.parent, goal=intent.goal, done_when=done,
                       attempt_of=predecessor, dependencies=tuple(depends_on))
    if differences := expected.differences(found):
        raise PolicyFault("record-exists", f"{successor} differs in {', '.join(differences)}")
