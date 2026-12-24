from pathlib import Path

from dan.landing.shared.commands import die
from dan.model.errors import GitError, JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def missing_folder(ports: LandingPorts, team: Team, rec: dict, tree: Path, *, force: bool, drop: bool) -> bool:
    """For --force or --drop, keep the tip and tell folder-remove whether to drop a registered tree before retirement."""
    if ports.files.is_link(tree) or ports.files.exists(tree):
        die(ports, f"{rec['wo']}: {tree} is still there; nothing recorded")
    repo = str(team.repo)
    branch = f"refs/heads/req/{rec['zone']}/{rec['workspace']}"
    backup = f"refs/backup/folder-remove/{rec['zone']}/{rec['workspace']}"
    zone = f"refs/heads/zone/{rec['zone']}"
    try:
        trees = ports.git_history.worktrees(repo)
        refs = ports.git_history.refs(repo, (branch, backup, zone))
    except GitError:
        if ports.files.exists(team.repo / ".git"):
            raise
        trees, refs = [], {}
    registered = _registered(trees, tree, branch, rec["workspace"])
    tip = refs.get(branch)
    if not drop:
        _require_force(ports, repo, rec, registered, tip, refs.get(zone), force)
    if not registered:
        rec.pop("drop_reason", None)
    if tip:
        if registered:
            ports.git_history.update_ref(repo, backup, tip, expected=tip if backup in refs else "")
            if not drop:
                rec["drop_reason"] = f"folder-remove: {rec['wo']}, tip kept at {backup}"
        ports.emit(f"{rec['wo']}: branch tip kept at {backup if registered else branch}")
    return registered


def _require_force(ports: LandingPorts, repo: str, rec: dict, registered: bool, tip: str | None,
                   upstream: str | None, force: bool) -> None:
    if registered and "joined" not in rec:
        if not force or not tip or not upstream or not ports.git_history.is_ancestor(repo, tip, upstream):
            die(ports, f"{rec['wo']}: no folder at {rec['tree']}; --drop --reason removes the registered worktree "
                       "and keeps the branch tip", 1)
    if not force:
        die(ports, f"{rec['wo']}: no folder at {rec['tree']}; --force retires the record and keeps the branch tip")


def _registered(trees, tree: Path, branch: str, name: str) -> bool:
    if any(w.branch == branch and Path(w.path) == tree for w in trees):
        return True
    if any(w.branch and w.branch.endswith(f"/{name}") for w in trees):
        raise JjError(f"another worktree holds workspace {name}, not {tree}")
    return False
