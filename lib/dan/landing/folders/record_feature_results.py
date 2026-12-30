from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def record_feature_results(ports: LandingPorts, zone: str, keys: list[tuple[str, str, dict[str, str]]]) -> None:
    """Record a passed zone run for each feature child it covered."""
    try:
        for key in keys:
            ports.feature_results.result(*key)
    except FeatureStoreFault as error:
        die(ports, f"zit {zone}: feature results: {error}", error.exit_code)
