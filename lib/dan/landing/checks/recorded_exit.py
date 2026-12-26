from dan.landing.checks.could_not_run import COULD_NOT_RUN
from dan.landing.checks.not_recorded import NotRecorded
from dan.ports.landing import LandingPorts


def recorded_exit(ports: LandingPorts, code: int, last: str | None, result: NotRecorded | None) -> int:
    """Print a tool-check run's last line now that recording it has ended with result, and return the run's exit.
    last is the pass line, None when the check could not run. A result that refuses prints the REFUSED line in place
    of last and turns a pass into COULD_NOT_RUN; one that does not refuse adds to the pass line that the run was not
    recorded, and keeps code."""
    match result:
        case NotRecorded(why, True):
            ports.output(f"tool-check: REFUSED: the check could not run: result not recorded: {why}")
            return code or COULD_NOT_RUN
        case NotRecorded(why, False) if last:
            ports.output(f"{last} (not recorded: {why})")
        case _ if last:
            ports.output(last)
    return code
