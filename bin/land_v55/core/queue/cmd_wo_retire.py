# cmd_wo_retire: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_wo_retire(team, a):
    """Close one git work order (problem 7): its tree removed, its branch kept as refs/archive/wo/<wo>, its record kept as
    <wo>.retired.json. Refused for a v5.5 request folder (folder-remove closes it) and while queued, and for a tree with
    uncommitted changes unless --force. The security findings in the tree's guard file are read before anything is
    removed (security_findings), and a guard file that cannot be read dies with the tree kept; once the record is
    retired, each is raised to the orchestrator (raise_security_findings): the tree was removed without a join, so
    no publish files them; they are raised only."""
    if not team.wo_file(a.wo).exists():
        # A tree with no record (a wo-cut that died before writing it): found by its folder, wo/<zone>/<wo>.
        found = [p for p in (team.root / "wo").glob(f"*/{a.wo}") if p.is_dir()]
        if len(found) != 1:
            die(f"unknown work order {a.wo}")
        team.save_wo({"wo": a.wo, "zone": found[0].parent.name, "tree": str(found[0]),
                      "branch": f"wo/{found[0].parent.name}/{a.wo}", "unregistered": True})
    rec = team.wo(a.wo)
    refuse_request_folder(rec, "remove it with folder-remove")
    if entry_path(team, a.wo):
        die(f"{a.wo} is queued: land-cancel it first")
    tree = Path(rec["tree"])
    try:
        findings = security_findings(tree) if tree.is_dir() else []
    except Exception as e:
        die(f"{a.wo}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")
    if tree.is_dir() and not (tree / ".git").exists():      # never became a git worktree: only a folder to remove
        if not a.force:
            die(f"{a.wo}: {tree} is not a git worktree; --force removes the folder")
        shutil.rmtree(tree)
    if tree.is_dir():
        dirty = out(tree, "status", "--porcelain", "--untracked-files=normal")   # a new file never added is work too
        if dirty and not a.force:
            die(f"{a.wo}: uncommitted changes in {tree}; commit them, or --force to drop them:\n{dirty[:800]}")
        merging = Path(out(tree, "rev-parse", "--path-format=absolute", "--git-dir"))
        for f in ("MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD"):
            if (merging / f).exists():
                git(tree, {"MERGE_HEAD": "merge", "REVERT_HEAD": "revert", "CHERRY_PICK_HEAD": "cherry-pick"}[f],
                    "--abort", check=False)
    branch = rec.get("branch") or f"wo/{rec['zone']}/{a.wo}"
    tip = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if tip:
        git(team.repo, "update-ref", f"refs/archive/wo/{a.wo}", tip)
    if tree.is_dir():
        # --force for git only on ours: git's own refusal backs the check up (Kong F-1: untracked files were dropped)
        r = git(team.repo, "worktree", "remove", *(["--force", "--force"] if a.force else []), str(tree), check=False)
        if r.returncode:
            die(f"{a.wo}: git would not remove {tree}: {r.stderr.strip()[:400]}")
    git(team.repo, "worktree", "prune", check=False)
    if tip:
        git(team.repo, "branch", "-D", branch, check=False)
    rec["retired"] = now()
    if a.reason:
        rec["retired_reason"] = a.reason
    save_record(team.wo_file(a.wo).with_suffix(".retired.json"), rec)
    team.wo_file(a.wo).unlink()
    raise_security_findings(team, rec, findings)
    print(f"retired {a.wo}" + (f" (branch kept as refs/archive/wo/{a.wo})" if tip else ""))
