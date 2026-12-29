from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

_CLOSED = (".retired.json", ".landed.json")


def feature_parents(ports: LandingPorts, team: LandingTeam) -> dict[str, str]:
    """{work order: parent} for every request record that names a feature parent; a live record wins."""
    parents: dict[str, str] = {}
    paths = ports.files.glob(team.dir / "wo", "*.json")
    for path in sorted(paths, key=lambda path: path.name.endswith(_CLOSED)):
        try:
            record = read_record(ports.files, path, {})
        except ValueError:
            continue
        if record.get("parent"):
            parents.setdefault(record["wo"], record["parent"])
    return parents
