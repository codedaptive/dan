from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.checks.detached_tree import detached_tree
from dan.landing.folders.copy_root_files import copy_root_files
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
    with detached_tree(ports, team, commit, prefix="dan-zit-") as tree:
        copy_root_files(ports, team, tree)
        failed: list[str] = []
        if not zit_passes(ports, team, tree, zone, failed=failed, slow=False, files=files) and not failed:
            return None
        return set(failed)
