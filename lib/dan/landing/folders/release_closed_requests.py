from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.record_outcome import record_outcome
from dan.landing.folders.waiting_members import waiting_members
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def release_closed_requests(ports: LandingPorts, team: Team, recs: list[dict]) -> None:
    """Release each closing request from the set naming it, leaving the set live even at the last close.
    Call it while the requests' records are still live: it saves them. It leaves their folders alone."""
    path = team.dir / SETS_FILE
    for rec in recs:
        for name, record in read_record(ports.files, path, {}).items():
            waiting = waiting_members(record["members"])
            if not names_request(waiting, rec["zone"], rec["wo"]):
                continue
            record_outcome(ports, team, name, record.get("named"), rec, None)
            break
