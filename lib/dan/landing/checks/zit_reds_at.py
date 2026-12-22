from pathlib import Path

from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.folders.validation import zit_passes
from dan.landing.landing.roots import lane_rec
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def zit_reds_at(
    ports: LandingPorts, team: LandingTeam, zone: str, commit: str, ids: set[str],
) -> set[str] | None:
    if lane_rec(team, zone).get("test"):
        return None
    paths = {bare_test_id(test).partition("::")[0] for test in ids}
    files = sorted(paths.intersection(ports.git_history.tree_names(str(team.repo), commit)))
    if not files:
        return set()
    scratch = Path(ports.files.temporary_folder(prefix="dan-zit-"))
    tree = scratch / "tree"
    try:
        ports.files.ensure_folder(tree)
        ports.git_history.add_worktree(str(team.repo), str(tree), commit, detached=True)
        try:
            failed: list[str] = []
            if not zit_passes(ports, team, tree, zone, failed=failed, slow=False, files=files) and not failed:
                return None
            return set(failed)
        finally:
            ports.git_history.remove_worktree(str(team.repo), str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)
