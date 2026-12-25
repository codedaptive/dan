from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncontained_tip
from dan.landing.folders.die_uncontained import die_uncontained
from dan.model.git import Worktree
from dan.ports.landing import LandingPorts


def refuse_uncontained(ports: LandingPorts, rec: dict, tree: Path, registered: Worktree | None, *, force: bool,
                       drop: bool) -> None:
    """Exit 1, with the folder untouched, when git history shows the zone lacks the request branch's work. A drop and
    a forced joined request pass, since both keep the tip; so does a folder that is missing, has no registered branch
    or is not its own work tree, which the removal itself answers for."""
    if drop or (force and "joined" in rec) or not (registered and registered.branch):
        return
    if not ports.files.is_dir(tree) or not own_work_tree(ports, tree):
        return
    if uncontained_tip(ports.git_history, str(tree), rec["zone"]):
        die_uncontained(ports, rec)
