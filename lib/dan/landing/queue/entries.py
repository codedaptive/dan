import json

from dan.ports.landing import LandingPorts
from dan.zone.storage import children


def entries(team, *, ports: LandingPorts):
    return sorted(p for p in children(team.dir / "queue", ports=ports) if p.suffix == ".json")


def entry_path(team, wo, *, ports: LandingPorts):
    for p in entries(team, ports=ports):
        if wo in json.loads(ports.files.read_text(p))["wos"]:
            return p
    return None
