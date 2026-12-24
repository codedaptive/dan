from dan.landing.folders.roots import root_file_paths
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def committed_root_files(ports: LandingPorts, team: LandingTeam, commit: str) -> list[str]:
    """The root_file_paths entries present in commit's tree, in their order."""
    names = set(ports.git_history.tree_names(str(team.repo), commit))
    return [path for path in root_file_paths(ports, team) if path in names]
