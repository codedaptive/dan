# remove_finished_v54_trees: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry reaches codeteam_unlanded_commits only through codeteam_carried_check; this file is unlanded_commits'
# one user in the namespace, so it imports it here.
from codeteam_unlanded_commits import unlanded_commits


def remove_finished_v54_trees(team: Team) -> None:
    """Remove the git worktrees of finished v5.4 work orders (records without "workspace"): the tool's own folders of
    finished work (Bob, 2026-11-23). A landed or retired order's tree under <team.root>/wo is removed with git, or
    deleted when git's removal leaves the folder, and its record gets "tree_removed". A tree git cannot read as a
    work tree, or one with uncommitted changes (but untracked root test records), is kept, named on one line, with
    no "tree_removed"; so is one whose removal the file system refuses, or whose guard file cannot be read, and the
    pass goes on. A removed tree's security findings are raised to the orchestrator once its record is saved
    (raise_security_findings): removed without a join, so no publish files them; they are raised only. A live order
    another landing carried (not queued, idle past [land].idle_hours by git_last_activity, a commit of its own since
    its cut, and none of its commits off landing) is retired with reason "carried" through wo-retire, which raises its
    security findings itself; wo-retire's refusal keeps a tree with uncommitted changes, named on one line."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in (team.dir / "wo").glob("*.json"):
        rec = _remove_finished_v54_trees_record(f)
        if rec is None:
            continue
        if f.name.endswith((".landed.json", ".retired.json")):
            try:
                _remove_finished_v54_trees_remove(team, f, rec)
            except OSError as ex:
                print(f"kept {rec['wo']}: {ex}")
        elif _remove_finished_v54_trees_carried(team, rec, limit):
            try:
                cmd_wo_retire(team, SimpleNamespace(wo=rec["wo"], force=False, reason="carried"))
            except OSError as ex:      # wo-retire's own file work (its record write or unlink)
                print(f"kept {rec['wo']}: {ex}")
            except SystemExit as ex:      # die() wrote its reason to stderr
                print(f"kept {rec['wo']}: wo-retire exit {ex.code}")


def _remove_finished_v54_trees_record(f):
    """The v5.4 record in `f` whose tree is still a folder, or None (also when it vanishes or is torn as it is read)."""
    try:
        rec = json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None
    return None if "workspace" in rec or not Path(rec["tree"]).is_dir() else rec


def _remove_finished_v54_trees_remove(team, f, rec):
    """Remove a finished order's tree when it sits under <team.root>/wo, is not a symlink, and git reads it as a work
    tree with no uncommitted change, and record it in `f`, then raise its security findings, read before the removal;
    a tree kept for git, its changes or a guard file that cannot be read is named on one line."""
    tree = Path(rec["tree"])
    if tree.is_symlink() or (team.root / "wo").resolve() not in tree.resolve().parents:
        return
    # Its own work tree, not a parent repository's: a folder inside another repository would read that one's status.
    if not own_work_tree(tree):
        print(f"kept {rec['wo']}: cannot check for changes in {tree}")
        return
    try:
        # A v5.4 record has no "paths", so every path in the tree counts.
        dirty = uncommitted(rec, except_records=True)
    except SystemExit:      # git status failed; die() wrote why to stderr
        print(f"kept {rec['wo']}: cannot check for changes in {tree}")
        return
    if dirty:
        print(f"kept {rec['wo']}: uncommitted changes in {tree}")
        return
    try:
        findings = security_findings(tree)
    except Exception as e:
        print(f"kept {rec['wo']}: its review findings cannot be read: {e}")
        return
    git(team.repo, "worktree", "remove", "--force", "--force", str(tree), check=False)
    if tree.is_dir():      # not (or no longer) a worktree git knows
        shutil.rmtree(tree)
    git(team.repo, "worktree", "prune", check=False)
    rec["tree_removed"] = now()
    save_record(f, rec)
    raise_security_findings(team, rec, findings)


def _remove_finished_v54_trees_carried(team, rec, limit):
    """Whether a live order's commits were all carried onto landing by another landing, its tree idle past `limit`."""
    if "cut" not in rec or entry_path(team, rec["wo"]):
        return False
    tree = Path(rec["tree"])
    last = git_last_activity(tree)[0]
    if last is None or time.time() - last <= limit:
        return False
    head = git(tree, "log", "-1", "--format=%ct", check=False).stdout.strip()
    # Both times are whole seconds, so a commit made in the cut's own second still counts as the order's own.
    return float(head or 0) >= dt.datetime.fromisoformat(rec["cut"]).timestamp() and \
        not unlanded_commits(str(tree), team.landing)
