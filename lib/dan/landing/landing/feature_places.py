import dan.landing.landing.integration as landing_integration
from dan.landing.landing.carried_children import carried_children
from dan.landing.landing.feature_parents import feature_parents
from dan.landing.landing.producer_links import producer_links
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def feature_places(
    ports: LandingPorts, team: LandingTeam, approved: dict[str, tuple], places: dict[tuple, tuple]
) -> dict[tuple, tuple]:
    """batch_queue's groups with each ready feature's squashes joined into one, producers first, at its latest
    approval. A feature that is not ready, or has a child neither in the group nor published, is left out whole."""
    parents = feature_parents(ports, team)
    if not parents:
        return places
    commits = {zone: landing_integration.zone_squash_commit(ports, team, zone) for zone in approved}
    carried = carried_children(ports, team, commits, parents)
    published = {wo for row in published_rows(ports, team) for wo in row.get("wos", ())}
    ready = {}
    for zones, at in _joined(places, carried).items():
        reason = _waits(ports, zones, carried, published)
        if reason is None:
            ready[_producers_first(ports, zones, carried)] = at
            continue
        for zone in zones:
            ports.emit(f"left out {approved[zone][1]} ({zone}): {reason}")
    return ready


def _joined(places: dict[tuple, tuple], carried: dict[str, dict[str, str]]) -> dict[tuple, tuple]:
    groups: list[tuple[tuple, tuple, set[str]]] = []
    for zones, at in places.items():
        parents = {parent for zone in zones for parent in carried[zone].values()}
        for other in [group for group in groups if group[2] & parents]:
            groups.remove(other)
            zones, at, parents = (*other[0], *zones), max(at, other[1]), parents | other[2]
        groups.append((zones, at, parents))
    return {zones: at for zones, at, _ in groups}


def _waits(
    ports: LandingPorts, zones: tuple, carried: dict[str, dict[str, str]], published: set[str]
) -> str | None:
    for parent in sorted({parent for zone in zones for parent in carried[zone].values()}):
        feature = ports.features.feature(parent)
        if not feature.parent_ready:
            return f"feature {parent} is not ready"
        missing = [
            child.id
            for child in feature.children
            if child.state != "withdrawn"
            and child.id not in published
            and not (child.group in zones and child.id in carried[child.group])
        ]
        if missing:
            return f"feature {parent} waits for {', '.join(missing)}"
    return None


def _producers_first(ports: LandingPorts, zones: tuple, carried: dict[str, dict[str, str]]) -> tuple:
    links = producer_links(ports, {zone: zone for zone in zones}, carried)
    waiting, order = list(zones), []
    while waiting:
        zone = next((z for z in waiting if not set(links.get(z, ())) & set(waiting)), waiting[0])
        order.append(zone)
        waiting.remove(zone)
    return tuple(order)
