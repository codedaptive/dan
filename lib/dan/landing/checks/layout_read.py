from dan.layout.layout_error import LayoutError
from dan.layout.parse_layout import parse_layout
from dan.model.layout import Layout
from dan.ports.landing import LandingPorts


LAYOUT_FILE = "layout.toml"


def read_layout(ports: LandingPorts, repo: str, revision: str) -> Layout | None:
    """Read the committed layout at revision, or None if it has none."""
    entry = ports.git_history.tree(repo, revision, paths=(LAYOUT_FILE,)).get(LAYOUT_FILE)
    if entry is None:
        return None
    try:
        return parse_layout(ports.git_history.blob(repo, entry.oid).decode())
    except UnicodeDecodeError as error:
        raise LayoutError(str(error)) from error
