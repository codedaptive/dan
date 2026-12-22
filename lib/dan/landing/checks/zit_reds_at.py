from pathlib import Path

from dan.landing.folders.validation import zit_passes
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def zit_reds_at(ports: LandingPorts, team: LandingTeam, zone: str, commit: str) -> set[str] | None:
    scratch = Path(ports.files.temporary_folder(prefix="dan-zit-"))
    tree = scratch / "tree"
    ids: list[str] = []
    try:
        ports.files.ensure_folder(tree)
        ports.git_history.add_worktree(str(team.repo), str(tree), commit, detached=True)
        try:
            zit_passes(ports, team, tree, zone, failed=ids, slow=False)
            return set(ids)
        finally:
            ports.git_history.remove_worktree(str(team.repo), str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)
