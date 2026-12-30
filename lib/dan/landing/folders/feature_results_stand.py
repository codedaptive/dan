from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.folders.feature_inputs import feature_inputs
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def feature_results_stand(ports: LandingPorts, team: Team, zone: str) -> bool:
    """Whether each joined feature child of the zone has a result made on its producers as they are now."""
    _, keys = feature_inputs(ports, team, zone)
    try:
        return all(ports.feature_results.evaluate(*key) for key in keys)
    except FeatureStoreFault as error:
        die(ports, f"zone {zone}: feature results: {error}", error.exit_code)
