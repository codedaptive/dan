from __future__ import annotations

import json
import re
from functools import partial

from dan.landing.features.check_order_identity import check_order_identity
from dan.landing.features.cut_child import cut_child
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.require_verified_predecessor import require_verified_predecessor
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.membership import warn_missing_partners
from dan.landing.moves.locks import file_lock
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.commands import CONFLICT, die
from dan.landing.wo_trees.attempt_entry import attempt_entry
from dan.landing.wo_trees.cut import cut_zone, emit_folder
from dan.landing.wo_trees.predecessor_link import predecessor_link
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp

_ORDINARY_ONLY = ("parent", "group", "depends_on", "goal", "done", "paths", "with_", "staff_as_orc")


def cut_attempt(ports: LandingPorts, team: Team, a) -> None:
    """`wo-cut --attempt-of PREDECESSOR [ZONE] SUCCESSOR`: cut the saved successor of a rejected request once, under a
    lock on the predecessor; a feature child is also cut under its slot's lock (cut_child). The rejection entry and
    SUCCESSOR are checked before the lock is made and read again under it."""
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
    if previous is None:
        previous = next((row for row in reversed(read_landing_rows(team, ports=ports))
                         if row.get("landed") == predecessor and "change_id" not in row), {})
    group, done = previous.get("zone"), previous.get("done")
    if not group or not done:
        die(ports, f"wo-cut --attempt-of {predecessor}: {predecessor} has no record holding its zone and how to tell "
                   "it is done")
    if zone not in (None, group):
        die(ports, f"wo-cut --attempt-of {predecessor}: {successor} belongs in zone {group}, not {zone}")
    _complete(ports, team, predecessor, entry, group, done)
    emit_folder(ports, f"wo-cut --attempt-of {predecessor}", successor, team.root / "wo" / group / successor)


def _complete(ports: LandingPorts, team: Team, predecessor: str, entry, group: str, done: str) -> None:
    """Unless the entry is consumed already, register the successor, make whatever of its folder and record is not
    made yet, then consume the entry. A feature child goes the way every feature child is cut (cut_child). The
    successor's own record says what is made locally, and a retired one's folder is never cut again."""
    if entry.consumed_by:
        return
    successor, intent = entry.outcome.successor, entry.intent
    link = predecessor_link(ports, team, predecessor, entry.root, _record(ports, team, predecessor)[0])
    facts = {"group": group, "parent": intent.parent, "goal": intent.goal, "done_when": done,
             "dependencies": intent.dependencies} | link
    rec, retired = _record(ports, team, successor)
    correction = {"root": entry.root, "submission_id": entry.submission_id, "successor": successor}
    if rec:
        kept = rec.get("correction") or {}
        if rec.get("attempt_of") != predecessor or not correction.items() <= kept.items():
            die(ports, f"wo-cut --attempt-of {predecessor}: work order {successor} exists and is not this correction")
        correction = kept
    fields = {"attempt_of": predecessor, "correction": correction}
    if intent.part:
        fields["part"] = intent.part
    if intent.parent:
        cut_child(ports, team, group, successor, intent.parent, list(intent.dependencies), None, intent.goal, done,
                  correction=fields, predecessor_facts=facts)
    else:
        _cut_folder(ports, team, entry, facts, rec, retired, fields)
    ports.rejection_history.consume(entry.root, entry.submission_id, successor=successor, team_root=team.root)


def _record(ports: LandingPorts, team: Team, wo: str) -> tuple[dict | None, bool]:
    """wo's live record, else its retired one, else None; and whether it is the retired one."""
    live = team.wo_file(wo)
    retired = not ports.files.exists(live)
    path = live.with_suffix(".retired.json") if retired else live
    if not ports.files.exists(path):
        return None, False
    return json.loads(ports.files.read_text(path)), retired


def _cut_folder(ports: LandingPorts, team: Team, entry, facts: dict, rec: dict | None, retired: bool,
                fields: dict) -> None:
    """The successor outside any feature: registered, and its folder and record made unless it is retired or its
    folder is there."""
    intent, successor = entry.intent, entry.outcome.successor
    group, done = facts["group"], facts["done_when"]
    register = partial(_register, ports, entry, facts, fields["attempt_of"])
    if retired or (rec and ports.files.exists(team.root / "wo" / group / successor)):
        register()
        return
    cut_zone(ports, team, group, successor, False, bool(rec))
    refuse_existing(ports, FeatureStore(ports, team).read(), successor)
    warn_missing_partners(ports, team, group, [])
    register()
    if not rec:
        team.save_wo({"wo": successor, "zone": group, "tree": str(team.root / "wo" / group / successor),
                      "goal": intent.goal, "done": done, **fields})
    wo_cut_folder(ports, team, group, successor, None, None, intent.goal, done, feature=fields)


def _register(ports: LandingPorts, entry, facts: dict, predecessor: str) -> None:
    """The successor's ccwko order outside any feature. One ccwko lacks is cut once require_verified_predecessor
    accepts predecessor, whatever the local record says. One it has is kept when it is this correction, and raises
    PolicyFault naming the differing fields when it is not."""
    intent, successor = entry.intent, entry.outcome.successor
    group, done = facts["group"], facts["done_when"]
    found = ports.feature_policy.order(successor, store=ports.promotion_store)
    if found is None:
        read = getattr(ports.feature_policy, "order_state", None)
        require_verified_predecessor(ports, f"wo-cut --attempt-of {predecessor}", predecessor, facts,
                                     read(predecessor, store=ports.promotion_store) if read else None)
        ports.feature_policy.cut(
            successor, store=ports.promotion_store, group=group, goal=intent.goal, done_when=done,
            at=stamp(ports.clock.now(), Stamp.UTC), actor=ports.actor, parent=None,
            depends_on=intent.dependencies, attempt_of=predecessor)
        return
    check_order_identity(found, successor, group=group, parent=None, goal=intent.goal, done_when=done,
                         attempt_of=predecessor, dependencies=intent.dependencies)
