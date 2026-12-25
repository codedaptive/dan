import json

from dan.landing.folders.cut import wo_cut_folder
from dan.landing.folders.guards import require_landing
from dan.landing.folders.membership import warn_missing_partners
from dan.landing.shared.commands import die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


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
    if staff_as_orc and zone not in team.zones:
        zone = "orc"  # a staff session's work order (designer, Kong): the orchestrator's walls
    if zone not in team.zones and zone != "orc":
        die(ports, f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if ports.files.exists(team.wo_file(wo)) and not (
        recut and team.wo(wo).get("zone") == zone and not ports.files.exists(team.root / "wo" / zone / wo)
    ):
        die(ports, f"work order {wo} exists")
    return zone


def cmd_wo_cut(ports: LandingPorts, team, a):
    """A ccwuji request folder (§3) whose record keeps the request's goal and done (§4 step 1: cut_task, which refuses a cut without them before anything is made; a staff session's
    cut needs neither and keeps those given). Prints the path, its only stdout."""
    require_landing(ports, "wo-cut", team)
    staff_as_orc = getattr(a, "staff_as_orc", False)
    partners = getattr(a, "with_", None)
    goal, done, recut = getattr(a, "goal", None), getattr(a, "done", None), False
    if not staff_as_orc:
        goal, done, recut = cut_task(ports, team, a.wo, goal, done)
    try:
        zone, partners = _cut_zone_and_partners(ports, team, a.zone, a.wo, staff_as_orc, recut, partners)
        path = wo_cut_folder(ports, team, zone, a.wo, getattr(a, "paths", None), partners, goal, done)
    except (JjError, ValueError) as e:
        die(ports, f"wo-cut {a.wo}: {e}", 3 if (getattr(e, "answer", None) or {}).get("exit") == 3 else 1)
    ports.emit(path)


def _cut_zone_and_partners(ports: LandingPorts, team, zone, wo, staff_as_orc, recut, partners):
    zone = cut_zone(ports, team, zone, wo, staff_as_orc, recut)
    if partners:
        partners = ports.cut_partners(team, zone, wo, partners)
    warn_missing_partners(ports, team, zone, partners or [])
    return zone, partners
