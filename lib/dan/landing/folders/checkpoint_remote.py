from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.landing.shared.commands import git
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def checkpoint_remote(ports: LandingPorts, team: Team) -> str | None:
    if team.m.get("v2", {}).get("save_push") is not True or team.m.get("local_only"):
        return None
    remote = team.m.get("heads_remote", "").strip() or "origin"
    if remote == "none":
        return None
    url = remote
    if not (Path(remote).is_absolute() or remote.startswith("file://")):
        url = git(ports, team.repo, "config", "--get", f"remote.{remote}.url", check=False).stdout.strip()
        if not url or (":" in url.partition("/")[0] and not url.startswith("file://")):
            return remote
    append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool="ccdan", version="unknown",
                 reason=f"save-push-local-remote {remote}: {url}", folder=str(team.repo), minutes_lost=0)
    return None
