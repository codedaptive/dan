from pathlib import Path

from dan.landing.folders.retirement import gone_workspace
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.zone.storage import is_file


def gitless_reason(ports: LandingPorts, tree: Path) -> str | None:
    """Why git cannot read the real directory tree: it has no .git, or git reads no work tree through its .git file.
    None for every other folder."""
    if gone_workspace(ports, tree):
        return f"no git dir: {tree} has no .git"
    marker = tree / ".git"
    if ports.files.is_link(tree) or ports.files.is_link(marker) or not is_file(marker, ports=ports):
        return None
    before, _, target = ports.files.read_text(marker, errors="replace").partition("gitdir: ")
    if before or not target.strip():
        return None
    try:
        if ports.git_history.inside_worktree(str(tree)):
            return None
    except GitError:
        pass
    return f"git dir {ports.files.resolve(tree / target.strip())} missing"
