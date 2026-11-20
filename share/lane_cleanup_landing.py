"""lane_cleanup_landing: delete a landed member's branch and worktree, unless the branch moved past its queued tip.

The landing merges the tip queued for the member. A commit made on the branch after the landing guard read it did
not land, so the branch is deleted with git's compare-and-delete (`update-ref -d <ref> <tip>`): git removes the ref
only while it still points at the queued tip. A second read of the head before a plain delete would leave a window
in which a later commit is lost. The branch and tree are kept only when the branch moved; a delete that failed for
any other reason still removes the tree and logs the failure.
"""
import sys
from collections.abc import Callable
from pathlib import Path


def lane_cleanup_landing(team, rec: dict, tip: str, *, git: Callable, branch_head: Callable[[Path, str], str | None],
                         session_of: Callable[[object, str], str], now: Callable[[], str]) -> str | None:
    """Delete rec's branch if it still points at tip, then remove its tree. A branch moved past tip: both are kept,
    rec["kept_branch"] is set, the zone (session_of(team, zone)) gets one NOTE and the moved head is returned.
    Any other failed delete (branch already gone, or still at tip): the tree is removed, the failure logged, and
    None returned, as after a successful delete."""
    wo = rec["wo"]

    def log_failure(args: tuple, result) -> None:
        team.log({"time": now(), "wos": [wo], "cleanup_error": " ".join(args),
                  "detail": result.stdout + result.stderr})

    def remove_tree() -> None:
        args = ("worktree", "remove", "--force", rec["tree"])
        result = git(team.repo, *args, check=False)
        if result.returncode:
            log_failure(args, result)

    delete = ("update-ref", "-d", f"refs/heads/{rec['branch']}", tip)
    deleted = git(team.repo, *delete, check=False)
    if not deleted.returncode:
        remove_tree()
        return None
    head = branch_head(team.repo, rec["branch"])
    if head is None or head == tip:
        remove_tree()
        log_failure(delete, deleted)
        return None
    rec["kept_branch"] = {"tip": tip, "head": head}
    team.notify(session_of(team, rec["zone"]), "NOTE",
                f"{wo}: landed at the queued tip {tip[:10]}, but its branch {rec['branch']} moved on "
                f"({tip[:10]} -> {head[:10]}). The later commits did not land; the branch and tree are kept. "
                f"Land those commits in a new work order.")
    team.log({"time": now(), "wos": [wo], "kept_branch": rec["kept_branch"]})
    print(f"{wo}: branch {rec['branch']} moved past the landed tip ({tip[:10]} -> {head[:10]}); "
          f"branch and tree kept", file=sys.stderr)
    return head
