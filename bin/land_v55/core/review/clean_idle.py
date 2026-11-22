# clean_idle: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_idle(team):
    """A work order tree with no commit and no edit for [land].idle_hours (6) gets `make zone-clean` once; it builds
    again through the caches when its lead comes back. A v5.5 request folder (a record with "workspace") is judged
    through jj, every other tree through git."""
    limit = float(team.c("idle_hours", 6)) * 3600
    config = None
    for f in (team.dir / "wo").glob("*.json"):
        if f.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = json.loads(f.read_text())
        except (FileNotFoundError, ValueError):      # landed or retired since the listing, or being written (D442)
            continue
        tree = Path(rec["tree"])
        if rec.get("cleaned") or not tree.is_dir():
            continue
        if "workspace" in rec:
            config = config or jj_config(team)
            last = _clean_idle_jj_last(tree, config)
        else:
            last = _clean_idle_git_last(team, rec, f, tree)
        if last is None:
            continue
        if time.time() - last > limit and any((tree / d).exists() for d in BUILD_OUTPUT_DIRS):
            env = dict(os.environ, MAKEFILES=str(HERE.parent / "zone" / "zone.mk"), CODETEAM_HOME=str(HERE.parent))
            subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=tree, env=env, capture_output=True)
            rec["cleaned"] = now()
            team.save_wo(rec)


def _clean_idle_jj_last(tree, config):
    """Epoch seconds of the request folder's last change (`@`'s committer time), or None when jj cannot say: the
    folder is skipped this pass, with no NOTE and no record change."""
    # --ignore-working-copy: an hourly housekeeping pass must not snapshot a lead's working copy (that would
    # auto-track unignored build output into the lead's change, walk the tree as in problem 27, and fail on a stale
    # workspace). Edits no jj command has snapshotted yet are not seen, so such a folder can look older than it is;
    # the clean only removes build output, which rebuilds.
    try:
        out = codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", "@",
                               "-T", 'committer.timestamp().format("%s")'], tree, config, None).stdout
    except codeteam_jj.JjError:
        return None
    return float(out.strip() or 0)


def _clean_idle_git_last(team, rec, f, tree):
    """Epoch seconds of the git tree's newest commit or edit, or None when it is not a git work tree."""
    head = git(tree, "log", "-1", "--format=%ct", check=False)
    if head.returncode:
        # Not a git work tree: skipped, and told to the orchestrator once (codeteam-jj #4406, D497: a folder
        # left holding only .codegraph/ made this call end queue-run, and launchd restarted it into the same exit).
        if not rec.get("not_a_git_tree"):
            rec["not_a_git_tree"] = now()
            team.save_wo(rec)
            team.notify(team.c("orchestrator", "orc"), "NOTE",
                        f"Work order {rec.get('wo', f.stem)}: its tree {tree} is not a git work tree "
                        f"({(head.stderr or head.stdout).strip()[:160]}), so the landing runner's idle clean "
                        "skips it. Move the folder aside, or retire the work order.")
        return None
    last = float(head.stdout.strip() or 0)
    # Newest edit: the files git sees as changed (ignored build output excluded), never a walk of the tree
    # (problem 27, 2026-11-08: moot's migrated request trees took 3 h 20 min to walk and held every landing).
    newest = 0.0
    st = git(tree, "status", "--porcelain", "--untracked-files=all", check=False)
    for line in st.stdout.splitlines()[:5000]:
        try:
            newest = max(newest, (tree / line[3:].split(" -> ")[-1].strip('"')).stat().st_mtime)
        except OSError:
            newest = time.time()
    return max(last, newest)
