from collections.abc import Iterator

from dan.landing.land_files import RETIRED_SETS_DIR
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def retired_sets(ports: LandingPorts, team: LandingTeam, name: str | None = None) -> Iterator[dict]:
    for path in sorted(ports.files.glob(team.dir / RETIRED_SETS_DIR, "*.retired.json")):
        key = path.name.removesuffix(".retired.json")
        if name is not None and key != name:
            continue
        record = read_record(ports.files, path, None)
        if record is not None:
            yield {**record, "name": key}
