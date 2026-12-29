from collections import defaultdict, deque

from dan.landing.folders.membership import landing_set, set_left_out
from dan.landing.landing.returning_partners import returning_partners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def batch_exclusions(
    ports: LandingPorts,
    team: LandingTeam,
    added: list[dict],
    pending: dict[str, str],
    failed: dict,
    outcome: str,
    carried: dict[str, dict[str, str]],
) -> dict[str, str | None]:
    """Map exclusions to their immediate cause, with None for the failed member and its set. A skipped member keeps its
    whole feature waiting; a conflicted one takes only its consumers."""
    name = failed["v55_set"]
    change = failed["change_id"]
    if name is not None and outcome == "skipped":
        ports.emit(f"skipped set {name}: it waits whole for the next batch")
    members = [failed, *added]
    for cid, zone in pending.items():
        held = landing_set(ports, team, zone)
        members.append({"change_id": cid, "zone": zone, "v55_set": held and held["name"]})
    excluded: dict[str, str | None] = {change: None}
    if name is not None:
        excluded.update((m["change_id"], None) for m in members if m.get("v55_set") == name)
    features = set(carried.get(change, {}).values()) if outcome == "skipped" else set()
    for member in members:
        if features & set(carried.get(member["change_id"], {}).values()):
            excluded.setdefault(member["change_id"], change)
    _assign_causes(returning_partners(ports, team, members, excluded, carried), excluded)
    for cid, zone in pending.items():
        if cid not in excluded:
            continue
        if excluded[cid] is None:
            set_left_out(ports, team, name, (outcome, change), cid, zone)
        else:
            ports.emit(f"skipped {cid}: its partner {excluded[cid]} is out; it waits for the next batch")
    return excluded


def _assign_causes(links: dict[str, list[str]], excluded: dict[str, str | None]) -> None:
    dependents: dict[str, list[str]] = defaultdict(list)
    for cid, partners in links.items():
        for partner in partners:
            dependents[partner].append(cid)
    pending = deque(excluded)
    while pending:
        cause = pending.popleft()
        for cid in dependents[cause]:
            if cid not in excluded:
                excluded[cid] = cause
                pending.append(cid)
