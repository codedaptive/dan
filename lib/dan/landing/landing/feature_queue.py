import dan.landing.landing.batch as landing_batch
import dan.landing.landing.integration as landing_integration
from dan.landing.landing.carried_children import carried_children
from dan.landing.landing.feature_parents import feature_parents
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def feature_queue(
    ports: LandingPorts, team: LandingTeam, what: str, change_id: str, zone: str, commit: str
) -> dict[str, str] | None:
    """The batch a named squash that carries a feature child lands with, {change_id: zone} producers first; None for a
    squash with no feature child. Refused (exit 5) while its feature waits."""
    parents = feature_parents(ports, team)
    if not carried_children(ports, team, {zone: commit}, parents)[zone]:
        return None
    queue = landing_batch.batch_queue(ports, team)
    if queue.get(change_id) != zone:
        die(ports, f"{what}: {change_id} waits for its feature")
    commits = {z: landing_integration.zone_squash_commit(ports, team, z) for z in queue.values()}
    carried = carried_children(ports, team, commits, parents)
    group, features = {zone}, set(carried[zone].values())
    while grown := {z for z, found in carried.items() if z not in group and features & set(found.values())}:
        group |= grown
        features |= {parent for z in grown for parent in carried[z].values()}
    return {cid: z for cid, z in queue.items() if z in group}
