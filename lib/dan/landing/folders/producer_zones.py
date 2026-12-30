from dan.landing.absent_parent import AbsentParent
from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def producer_zones(ports: LandingPorts, rec: dict) -> dict[str, str]:
    """The zone of each producer the request's feature child depends on, its own zone's producers left out."""
    if "parent" not in rec:
        return {}
    try:
        children = {child.id: child for child in ports.features.feature(rec["parent"]).children}
    except (AbsentParent, FeatureStoreFault) as error:
        die(ports, f"{rec['wo']}: feature {rec['parent']}: {error}", error.exit_code)
    return {name: children[name].group for name in children[rec["wo"]].dependencies
            if children[name].group != rec["zone"]}
