from dan.ports.landing import LandingPorts


def name_child(ports: LandingPorts, wo: str, parent: str, zone: str, dependencies: tuple[str, ...]) -> None:
    """Record wo as the parent's child in zone, unless it already is that open child with those producers."""
    child = next((child for child in ports.features.feature(parent).children if child.id == wo), None)
    if (child is None or (child.state, child.group) != ("open", zone)
            or not set(dependencies) <= set(child.dependencies)):
        ports.features.cut(wo, parent=parent, group=zone, depends_on=dependencies)
