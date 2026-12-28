from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncontained_tip
from dan.landing.folders.die_uncontained import die_uncontained
from dan.landing.folders.unpublished_commit import unpublished_commit
from dan.landing.shared.commands import die
from dan.model.git import Worktree
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_uncontained(ports: LandingPorts, team: Team, rec: dict, tree: Path, registered: Worktree | None, *,
                       force: bool, drop: bool) -> None:
    """Unless dropping, require publication for forced joined requests and zone containment for other live branches."""
    if drop:
        return
    if force and "joined" in rec:
        if reason := unpublished_commit(ports, team, rec):
            die(ports, reason, 1)
        return
    if not (registered and registered.branch):
        return
    if not ports.files.is_dir(tree) or not own_work_tree(ports, tree):
        return
    if uncontained_tip(ports.git_history, str(tree), rec["zone"]):
        die_uncontained(ports, rec)
