# put_back_set_merge: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def put_back_set_merge(rec: dict) -> None:
    """Put a tree that a dead land left on its landing set's merge back on its branch, before this land reads it.
    check_combined_members' finally does that when a land ends, SIGTERM and SIGHUP included, but not after SIGKILL, and
    not when the checkout itself fails: in the 09:00 disk-full window it left server's and sync's trees on their
    merges, and the next land of server was refused for its partner's docs file (Orc-Tessera #4106, D401). Called
    only inside stage_admit, which has refused every live land holding this work order, so no live run owns the
    merge. Only a tree whose HEAD is its branch's tip, or merge commits along the first parent on top of it, with no
    tracked change and no merge under way, is put back; any other state is left as it is."""
    tree, branch = rec.get("tree"), rec.get("branch")
    if not tree or not branch or not Path(tree).is_dir():
        return
    if git(tree, "symbolic-ref", "-q", "HEAD", check=False).returncode == 0:
        return                                          # on a branch: the usual case
    tip = git(tree, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    head = git(tree, "rev-parse", "-q", "--verify", "HEAD", check=False).stdout.strip()
    if not tip or not head:
        return
    if head != tip:
        line = [row.split() for row in
                out(tree, "rev-list", "--first-parent", "--parents", "-n", "100", f"{tip}..{head}").splitlines()]
        if not line or any(len(row) < 3 for row in line) or line[-1][1] != tip:
            return
    if (git(tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
            or out(tree, "status", "--porcelain", "--untracked-files=no")):
        return
    git(tree, "checkout", "-q", branch)
    print(f"{rec['wo']}: its tree was left on a landing set's merge ({head[:10]}) by a land no longer running; "
          f"put back on {branch} ({tip[:10]})", flush=True)
