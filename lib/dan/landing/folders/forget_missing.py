from pathlib import Path

from dan.landing.folders.missing_folder import missing_folder
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.ting_index import forget_gone_folder
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def forget_missing(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> None:
    """Drop what is still registered for a folder that is already gone."""
    registered = missing_folder(ports, team, rec, tree, force=True, drop=True)
    remove_request_tree(ports, team, rec, drop=registered, force=True)
    forget_gone_folder(ports, team.repo, tree)
