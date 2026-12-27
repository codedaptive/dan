from dan.failures.append_fault import append_fault
from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.local_remote import LocalRemote
from dan.landing.folders.missing_remote import MissingRemote
from dan.landing.shared.fault_notice import fault_notice
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.model.text_without_credentials import text_without_credentials
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

LOCAL = "local remote "


def _refused(ports: LandingPorts, team: Team, reason: str) -> None:
    record = append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool="ccdan", version="unknown",
                          reason=text_without_credentials(reason), folder=str(team.repo), minutes_lost=0)
    fault_notice(ports, team, record)


def save_push_remote(ports: LandingPorts, team: Team, *, pass_missing: bool = False) -> str | None:
    if team.m.get("v2", {}).get("save_push") is not True:
        return None
    named, why = checkpoint_remote_reason(team.m)
    if named is None and why.startswith(LOCAL):
        local = why.removeprefix(LOCAL)
        return _refused(ports, team, f"save-push-local-remote {local}: {local}")
    try:
        return checkpoint_remote(ports, team)
    except MissingRemote as error:
        _refused(ports, team, f"save-push-missing-remote {error.remote}: no such remote")
        return error.remote if pass_missing else None
    except LocalRemote as error:
        return _refused(ports, team, f"save-push-local-remote {error}")
