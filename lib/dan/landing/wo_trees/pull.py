from dan.landing.folders.guards import refuse_request_folder
from dan.landing.queue.merge import merge_failure
from dan.landing.shared.commands import CONFLICT, die, git, out
from dan.ports.landing import LandingPorts


def cmd_wo_pull(ports: LandingPorts, team, a):
    raise SystemExit(wo_pull(ports, team, team.wo(a.wo), landing=a.landing))


def wo_pull(ports: LandingPorts, team, rec, landing=False):
    refuse_request_folder(ports, rec, "wo-pull merges into git work order trees only")
    tree = rec["tree"]
    if out(ports, tree, "status", "--porcelain", "--untracked-files=no"):
        die(ports, f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    # --landing merges the landing branch, so a conflict with work already landing is resolved in the tree.
    branch = team.landing if landing else team.integration
    r = git(ports, tree, "merge", "--no-edit", "-q", branch, check=False)
    if r.returncode:
        ports.emit(
            f"{rec['wo']}: merging {branch} {merge_failure(tree, r, ports=ports)}\n"
            "Resolve it in the work order tree and commit, then queue it again."
        )
        return CONFLICT
    return 0
