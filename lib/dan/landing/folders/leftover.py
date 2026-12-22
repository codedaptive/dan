from contextlib import suppress
from pathlib import Path

from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _checkout(ports: LandingPorts, tree: Path) -> list[str]:
    details = ["no branch"]
    if ports.files.is_link(tree) or not ports.files.exists(tree / ".git"):
        return details
    with suppress(GitError):
        if branch := ports.git_history.symbolic_ref(str(tree)):
            details[0] = f"branch {branch}"
    with suppress(GitError):
        lock = Path(ports.git_history.git_dir(str(tree))) / "index.lock"
        if ports.files.exists(lock):
            details.append(str(lock))
    return details


def leftover(ports: LandingPorts, team: Team, tree: Path, reason: str) -> str:
    files = ports.files
    if files.is_link(tree):
        contents = f"a symlink to {files.link_target(tree)}"
    elif files.is_dir(tree):
        contents = ", ".join(sorted(files.list_folder(tree)))
    else:
        contents = tree.name
    registered = False
    with suppress(GitError):
        resolved = files.resolve(tree)
        registered = any(files.resolve(w.path) == resolved for w in ports.git_history.worktrees(str(team.repo)))
    return "; ".join([
        f"left: {contents}", *_checkout(ports, tree),
        "registered as a git worktree" if registered else "not a registered git worktree",
        f"removal: {reason}",
    ])
