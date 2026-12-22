import json
import math

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .folder_report import folder_report


def idle_sweep_due(team: LandingTeam, *, ports: LandingPorts) -> bool:
    try:
        stamp = json.loads(ports.files.read_text(folder_report(team)))["time"]
    except (OSError, ValueError, KeyError, TypeError):
        return True
    if type(stamp) not in (int, float) or not math.isfinite(stamp):
        return True
    return ports.clock.now() - stamp >= 86400
