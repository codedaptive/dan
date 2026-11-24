# wo_pull: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def wo_pull(team, rec, landing=False):
    refuse_request_folder(rec, "wo-pull merges integration into git work order trees only")
    tree = rec["tree"]
    if out(tree, "status", "--porcelain", "--untracked-files=no"):
        die(f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    # --landing merges the landing branch, so a conflict with work already landing is resolved in the tree.
    branch = team.landing if landing else team.integration
    r = git(tree, "merge", "--no-edit", "-q", branch, check=False)
    if r.returncode:
        print(f"{rec['wo']}: merging {branch} {merge_failure(tree, r)}\n"
              "Resolve it in the work order tree and commit, then queue it again.")
        return CONFLICT
    return 0
