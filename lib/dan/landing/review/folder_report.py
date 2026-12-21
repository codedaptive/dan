from pathlib import Path

from dan.ports.team import LandingTeam


def folder_report(team: LandingTeam) -> Path:
    return Path(team.c("folder_report", team.dir / "folder-sweep.json"))
