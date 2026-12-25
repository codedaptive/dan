from pathlib import Path

from dan.landing.folders.changes import save_unsaved_diff
from dan.landing.shared.commands import die
from dan.landing.shared.literal_git import literal_git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _contained(ports: LandingPorts, tree: str, zone: str) -> bool:
    history = ports.git_history
    branch = f"refs/heads/zone/{zone}"
    upstream = history.refs(tree, (branch,)).get(branch)
    if not upstream:
        return False
    return history.is_ancestor(tree, history.resolve(tree), upstream)


def _lock_paths(dirty: str) -> tuple[str, ...]:
    paths = []
    for entry in dirty.split("\n"):
        path = entry[3:]
        if entry[:3] not in (" M ", "M  ", "MM ") or Path(path).name != "Cargo.lock":
            return ()
        paths.append(path)
    return tuple(paths)


def check_dirty_removal(ports: LandingPorts, team: Team, rec: dict, dirty: str, *, force: bool) -> None:
    tree, zone, wo = rec["tree"], rec["zone"], rec["wo"]
    if force:
        if not _contained(ports, tree, zone):
            die(ports, f"{wo}: its branch is not contained in zone/{zone}: its work never joined; "
                       "nothing saved or discarded; --force --drop --reason saves it and removes it", 1)
        return
    paths = _lock_paths(dirty)
    if not paths or not _contained(ports, tree, zone):
        die(ports, f"{wo}: uncommitted changes in {tree}; --force saves them to a diff under discarded/ "
                   f"before removal (--force --drop --reason when its work never joined):\n{dirty[:800]}")
    saved = save_unsaved_diff(ports, team, rec)
    ports.emit(f"{wo}: Cargo.lock change saved to {saved}")
    literal_git(ports, tree, "restore", "--source=HEAD", "--staged", "--worktree", "--", *paths)
