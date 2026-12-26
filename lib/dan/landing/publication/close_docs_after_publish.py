from dan.landing.folders.docs_close import close_docs_folders
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def close_docs_after_publish(ports: LandingPorts, team: Team) -> None:
    """Close the published docs folders. An error is one stderr line, since the publish has happened."""
    try:
        close_docs_folders(ports, team)
    except Exception as error:
        ports.emit(f"docs-close not run: {error}", file=ports.stderr())
