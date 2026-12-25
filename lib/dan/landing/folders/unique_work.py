from pathlib import Path

from dan.landing.folders.changes import uncontained_tip
from dan.landing.folders.remote_push import push_to_remote
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_unique_work(ports: LandingPorts, team: Team, zone: str, tree: Path, *, joined: bool) -> tuple[str, str] | None:
    remote = team.c("zone_remote", None)
    if joined and not remote:
        raise GitError("[land] zone_remote is not set in the manifest")
    history = ports.git_history
    if not ports.files.is_dir(tree) or not history.inside_worktree(str(tree)):
        return None
    if ports.files.resolve(Path(history.root(str(tree)))) != ports.files.resolve(tree):
        return None
    tip = uncontained_tip(history, str(tree), zone, remote)
    if not tip:
        return None
    return push_to_remote(ports, team, zone, tip, to_zone=False)
