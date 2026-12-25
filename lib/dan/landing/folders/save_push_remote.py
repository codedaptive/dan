from dan.failures.append_fault import append_fault
from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.missing_remote import MissingRemote
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def save_push_remote(ports: LandingPorts, team: Team) -> str | None:
    """The checkpoint remote while v2.save_push is on. A local remote writes one fault line and counts as none; a name
    the repo does not configure is returned as it is."""
    if team.m.get("v2", {}).get("save_push") is not True:
        return None
    try:
        return checkpoint_remote(ports, team)
    except MissingRemote as error:
        return error.remote
    except LocalRemote as error:
        append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool="ccdan", version="unknown",
                     reason=f"save-push-local-remote {error}", folder=str(team.repo), minutes_lost=0)
        return None
