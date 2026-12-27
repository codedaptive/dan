from pathlib import Path

from dan.landing.folders.unique_work import keep_unique_work
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_request_work(ports: LandingPorts, team: Team, rec: dict, *, joined: bool) -> str | None:
    checkpoint = keep_unique_work(ports, team, rec, Path(rec["tree"]), joined=joined)
    if checkpoint is None:
        return None
    ref, sha = checkpoint
    ports.emit(f"{rec['wo']}: unique work kept at {ref} {sha}")
    return ref
