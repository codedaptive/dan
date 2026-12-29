import json

from dan.landing.features.cut_child import cut_child
from dan.landing.features.cut_parent import cut_parent
from dan.landing.features.refuse_existing import refuse_existing
from dan.landing.features.store import FeatureStore
from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.guards import require_landing
from dan.landing.folders.membership import warn_missing_partners
from dan.landing.records.append_shadow_rows import append_shadow_rows
from dan.landing.shared.commands import CONFLICT, die
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.stamp import Stamp, stamp


def cut_task(ports: LandingPorts, team: Team, wo: str, goal: str | None, done: str | None) -> tuple[str, str, bool]:
    """The goal and done a cut keeps in its record (SPEC v5.5 §4 step 1), and whether the live record
    already holds both, so the cut is the same request cut again. A value given (not blank) is kept exactly as given;
    a missing or blank one comes from the request's earlier record (the live one, else the <wo>.retired.json a join
    leaves, read only when needed), and only when that record holds both. One that neither gives refuses the
    cut, naming each missing flag, before anything is made."""

    def filled(value):
        return bool(value and value.strip())

    live = team.wo_file(wo)
    rec = json.loads(ports.files.read_text(live)) if ports.files.exists(live) else {}
    recut = filled(rec.get("goal")) and filled(rec.get("done"))
    given = {"goal": goal, "done": done}
    if not ports.files.exists(live) and not all(map(filled, given.values())):
        retired = live.with_suffix(".retired.json")
        rec = json.loads(ports.files.read_text(retired)) if ports.files.exists(retired) else {}
    earlier = rec if filled(rec.get("goal")) and filled(rec.get("done")) else {}
    kept = {key: value if filled(value) else earlier.get(key) for key, value in given.items()}
    missing = [f"--{key}" for key, value in kept.items() if not filled(value)]
    if missing:
        die(
            ports,
            f"wo-cut {wo}: missing {' and '.join(missing)}: a request is cut with its goal and how to tell it is done",
        )
    return kept["goal"], kept["done"], recut


def cut_zone(ports: LandingPorts, team: Team, zone: str, wo: str, staff_as_orc: bool, recut: bool = False) -> str:
    """The zone a new work order is cut in; refuses an unknown zone and a work order that exists. A recut (a
    request whose live record already holds its goal and done, cut again: SPEC v5.5 §4 step 1) passes only when the
    live record's own zone is the zone cut and its request folder there is gone, so a cut never writes over the record
    of a request whose folder is still there, nor moves a request to another zone."""
    zone = _staff_zone(team, zone, staff_as_orc)
    if zone not in team.zones and zone != "orc":
        die(ports, f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if ports.files.exists(team.wo_file(wo)) and not (
        recut and team.wo(wo).get("zone") == zone and not ports.files.exists(team.root / "wo" / zone / wo)
    ):
        die(ports, f"work order {wo} exists")
    return zone


def _staff_zone(team: Team, zone: str, staff_as_orc: bool) -> str:
    """A staff session's work order outside every zone takes the orchestrator's walls."""
    return "orc" if staff_as_orc and zone not in team.zones else zone


def emit_folder(ports: LandingPorts, what: str, wo: str, path) -> None:
    """Print the request folder's path, the only stdout, or say that it is gone and stays so."""
    if ports.files.exists(path):
        ports.emit(path)
    else:
        ports.emit(f"{what}: {wo} was already cut and its folder is gone; nothing reopened", file=ports.stderr())


def cmd_wo_cut(ports: LandingPorts, team, a):
    """A ccwuji request folder (§3) whose record keeps the request's goal and done (§4 step 1: cut_task, which refuses a cut without them before anything is made; a staff session's
    cut needs neither and keeps those given). Prints the path, its only stdout. A feature's parent (§17A step 1) gets
    no folder."""
    require_landing(ports, "wo-cut", team)
    if getattr(a, "attempt_of", None) is not None:
        from dan.landing.wo_trees.cut_attempt import cut_attempt

        cut_attempt(ports, team, a)
        return
    staff_as_orc = getattr(a, "staff_as_orc", False)
    partners = getattr(a, "with_", None)
    parent, paths = getattr(a, "parent", None), getattr(a, "paths", None)
    zone, wo = _cut_names(ports, a)
    goal, done, recut = getattr(a, "goal", None), getattr(a, "done", None), False
    if parent:
        try:
            path = cut_child(ports, team, _staff_zone(team, zone, staff_as_orc), wo, parent,
                             getattr(a, "depends_on", None), paths, goal, done, staff_as_orc=staff_as_orc)
        except (JjError, ValueError) as e:
            die(ports, f"wo-cut {wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
        emit_folder(ports, "wo-cut", wo, path)
        return
    if zone is not None:
        refuse_existing(ports, FeatureStore(ports, team).read(), wo)
    if not staff_as_orc:
        goal, done, recut = cut_task(ports, team, wo, goal, done)
    if zone is None:
        cut_parent(ports, team, wo, goal, done)
        return
    try:
        zone, partners = _cut_zone_and_partners(ports, team, zone, wo, staff_as_orc, recut, partners)
        path = wo_cut_folder(ports, team, zone, wo, paths, partners, goal, done)
    except (JjError, ValueError) as e:
        die(ports, f"wo-cut {wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
    if not parent:
        _cut_order(ports, team, zone, wo, goal, done)
    ports.emit(path)


def _cut_order(ports: LandingPorts, team: Team, zone: str, wo: str, goal: str | None, done: str | None) -> None:
    """The request's ccwko order. An order already recorded under this id is success; any other fault is a shadow
    row and never refuses the cut."""
    try:
        ports.feature_policy.cut(
            wo, store=ports.promotion_store, group=zone,
            goal=goal if goal and goal.strip() else f"staff work order {wo}",
            done_when=done if done and done.strip() else "not given",
            at=stamp(ports.clock.now(), Stamp.UTC), actor=ports.env.get("CODETEAM_SESSION") or "codeteam-land")
        return
    except PolicyFault as fault:
        if fault.outcome == "record-exists":
            return
        reasons = {"fault": fault.outcome, "detail": fault.detail}
    except (OSError, ValueError) as error:
        reasons = {"fault": "io-error", "detail": str(error)}
    append_shadow_rows(ports, team, [{"kind": "cut", "order": wo, "at": None, "reasons": reasons}])


def _cut_names(ports: LandingPorts, a) -> tuple[str | None, str]:
    """(zone, wo) of one wo-cut form (SPEC v5.5 §17A step 1): `ZONE WO`; `WO --parent P --group ZONE
    [--depends-on WO ...]`, a feature child; or `P` alone, a feature's parent, which has no zone."""
    parent, group, depends_on = (getattr(a, name, None) for name in ("parent", "group", "depends_on"))
    partners = getattr(a, "with_", None)
    if not a.zone:
        die(ports, "wo-cut: name the work order", CONFLICT)
    if parent:
        if a.wo or not group or partners:
            die(ports, "wo-cut: cut a feature child as WO --parent P --group ZONE [--depends-on WO ...]", CONFLICT)
        return group, a.zone
    if group or depends_on:
        die(ports, "wo-cut: --group and --depends-on need --parent", CONFLICT)
    if a.wo:
        return a.zone, a.wo
    if partners or getattr(a, "paths", None):
        die(ports, "wo-cut: a feature's parent holds no folder: it takes no --with or --paths", CONFLICT)
    return None, a.zone


def _cut_zone_and_partners(ports: LandingPorts, team, zone, wo, staff_as_orc, recut, partners):
    zone = cut_zone(ports, team, zone, wo, staff_as_orc, recut)
    if recut:
        rec = team.wo(wo)
        if "correction" in rec and "workspace" not in rec:
            die(ports, f"wo-cut {wo}: its correction cut did not finish; run wo-cut --attempt-of "
                       f"{rec['attempt_of']} {wo}")
    if partners:
        partners = ports.cut_partners(team, zone, wo, partners)
    warn_missing_partners(ports, team, zone, partners or [])
    return zone, partners
