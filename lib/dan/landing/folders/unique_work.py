from pathlib import Path

from dan.landing.folders.changes import own_work_tree, uncontained_tip
from dan.landing.folders.remote_push import push_to_remote
from dan.landing.folders.request_branch_tip import request_branch_tip
from dan.landing.shared.remote_timeout import remote_timeout
from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_unique_work(ports: LandingPorts, team: Team, rec: dict, tree: Path, *,
                     joined: bool) -> tuple[str, str] | None:
    """Push the request's tip to a checkpoint ref when the zone does not contain its work, and return the ref and SHA.
    The tip is the folder's, or req/<zone>/<workspace>'s in the team's repository when the folder is not its own work
    tree. With neither, a joined request raises GitError and an unjoined one has nothing to keep."""
    remote = team.c("zone_remote", None)
    if joined and not remote:
        raise GitError("[land] zone_remote is not set in the manifest")
    history, repo = ports.git_history, str(team.repo)
    if ports.files.is_dir(tree) and own_work_tree(ports, tree):
        tip = history.resolve(str(tree))
    else:
        branch, tip = request_branch_tip(ports, team, rec)
        if not tip and joined:
            raise GitError(f"cannot read the tip of {branch}: {tree} is not its own work tree and "
                           f"{repo} has no such branch")
    if not tip:
        return None
    return _push_unique(ports, team, rec["zone"], tip, remote)


def _push_unique(ports: LandingPorts, team: Team, zone: str, tip: str,
                 remote: str | None) -> tuple[str, str] | None:
    try:
        if uncontained_tip(ports.git_history, str(team.repo), tip, zone, remote,
                           timeout=remote_timeout(team)) is None:
            return None
        return push_to_remote(ports, team, zone, tip, to_zone=False)
    except GitError as error:
        if (token := timed_out(error)) is None:
            raise
        raise GitError(f"{token}: {error}", timeout=error.timeout) from error
