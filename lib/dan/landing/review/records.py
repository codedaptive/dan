"""Records for landing reviews."""
import errno
import json

from dan.paths.lane import safe
from dan.ports.landing import LandingPorts


# features: land/features/<feature>.json


def read_landing_rows(team, *, required=False, ports: LandingPorts) -> list[dict]:
    p = team.dir / "landed.log"
    return [json.loads(line) for line in ports.files.read_text(p).splitlines() if line.strip()] if required or ports.files.exists(p) else []


def tree_record(f, *, ports: LandingPorts):
    """A listed order can disappear during retirement or be halfway through a write."""
    try:
        return json.loads(ports.files.read_text(f))
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
    except ValueError:
        pass
    return None


def review_path(team, wo):
    return team.dir / "reviews" / f"{safe(wo)}.json"


def guard_name(team):
    return team.c("kong", team.m.get("guard", "Kong"))
