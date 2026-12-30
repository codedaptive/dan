from dan.landing.shared.commands import now
from dan.ports.landing import LandingPorts


def name_child(ports: LandingPorts, wo: str, parent: str, zone: str, dependencies: tuple[str, ...]) -> None:
    """Record wo as the parent's child in zone; one already open there gains the producers it lacks."""
    child = next((child for child in ports.features.feature(parent).children if child.id == wo), None)
    if child is None or (child.state, child.group) != ("open", zone):
        ports.features.cut(wo, parent=parent, group=zone, depends_on=dependencies)
        return
    ports.features.add_dependencies(wo, depends_on=dependencies, at=now(ports), actor=ports.actor)
