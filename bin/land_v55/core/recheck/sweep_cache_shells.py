# sweep_cache_shells: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def sweep_cache_shells(team: Team) -> None:
    """Delete each request-folder shell <team.root>/wo/<zone>/<name> (a real directory) that no open work order's
    record names and that holds only generated entries (generated_cache), or nothing; print one line naming a shell
    that holds anything else, which it keeps. A folder an open record's tree names is left, silently. The entries
    are judged before the records are read: wo_cut_folder saves a record before ccwuji makes its folder, so a folder cut
    after the judging is already named."""
    wo_root = team.root / "wo"
    if not wo_root.is_dir():
        return
    for zone in sorted(wo_root.iterdir()):
        if zone.is_symlink() or not zone.is_dir():
            continue
        for tree in sorted(zone.iterdir()):
            if tree.is_symlink() or not tree.is_dir():
                continue
            shell = cache_shell(tree)
            named = {Path(rec["tree"]).resolve() for _, rec in open_records(team) if rec.get("tree")}
            if tree.resolve() in named:
                continue
            if shell:
                shutil.rmtree(tree)
                continue
            other = sorted(entry.name for entry in tree.iterdir() if not generated_cache(entry))
            print(f"kept {tree}: no open work order names it, and it holds {', '.join(other[:10])}", flush=True)
