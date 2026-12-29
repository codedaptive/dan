from dan.ports.landing import LandingPorts


def producer_links(
    ports: LandingPorts, zones: dict[str, str], carried: dict[str, dict[str, str]]
) -> dict[str, list[str]]:
    """{consumer key: [producer keys]} between the squashes in zones ({key: zone}). A child belongs to the squash of
    its group, so a producer's commits in a consumer's zone history do not stand for the producer."""
    parents = {parent for key in zones for parent in carried.get(key, {}).values()}
    children = [child for parent in sorted(parents) for child in ports.features.feature(parent).children]
    owners = {
        child.id: key
        for key, zone in zones.items()
        for child in children
        if child.group == zone and child.id in carried.get(key, {})
    }
    links: dict[str, list[str]] = {}
    for child in children:
        if child.id not in owners:
            continue
        consumer = owners[child.id]
        for producer in (owners[name] for name in child.dependencies if name in owners):
            if producer != consumer and producer not in links.setdefault(consumer, []):
                links[consumer].append(producer)
    return links
