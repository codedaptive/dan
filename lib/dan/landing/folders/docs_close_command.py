import sys

from dan.landing.folders.docs_close import close_docs_folders
from dan.landing.folders.guards import require_v55
from dan.ports.landing import LandingPorts


def cmd_docs_close(ports: LandingPorts, team, a) -> None:
    """Close the docs folders whose approved commit is on base. Exits as close_docs_folders returns."""
    require_v55(ports, "docs-close", team)
    if code := close_docs_folders(ports, team):
        sys.exit(code)
