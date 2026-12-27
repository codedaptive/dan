from contextlib import suppress

from dan.failures.append_unless_logged import append_unless_logged
from dan.landing.shared.fault_notice import fault_notice
from dan.landing.shared.v54_refused import V54Refused
from dan.manifest.v54_refusal import v54_refusal
from dan.paths.fault_log import fault_log_path
from dan.paths.program_name import program_name
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def refuse_v54(ports: LandingPorts, team: LandingTeam, m: dict) -> None:
    line = v54_refusal(m)
    if line is None:
        return
    with suppress(OSError):
        record = append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool=program_name("codeteam"),
                                      version="5.5", reason="v54-refused", folder=str(team.manifest), minutes_lost=0.0)
        fault_notice(ports, team, record)
    ports.emit(line, file=ports.stderr())
    raise V54Refused(line)
