from dan.landing.records.object_rows import read_object_rows
from dan.ports.landing import LandingPorts


def carried_rows(ports: LandingPorts, team, wo: str) -> list[dict]:
    """The work order's tool-check rows carried from an earlier tree, in file order."""
    return [row for row in read_object_rows(ports, team.dir / "checks" / f"{wo}.jsonl") if "carried_from" in row]
