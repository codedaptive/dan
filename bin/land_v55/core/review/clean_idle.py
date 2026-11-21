# clean_idle: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_idle(team):
    """A work order tree with no commit and no edit for [land].idle_hours (6) gets `make zone-clean` once; it builds
    again through the caches when its lead comes back."""
    limit = float(team.c("idle_hours", 6)) * 3600
    for f in (team.dir / "wo").glob("*.json"):
        if f.name.endswith(".landed.json"):
            continue
        try:
            rec = json.loads(f.read_text())
        except (FileNotFoundError, ValueError):      # landed or retired since the listing, or being written (D442)
            continue
        tree = Path(rec["tree"])
        if rec.get("cleaned") or not tree.is_dir():
            continue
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
            continue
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
        if time.time() - max(last, newest) > limit and any((tree / d).exists() for d in BUILD_OUTPUT_DIRS):
            env = dict(os.environ, MAKEFILES=str(HERE.parent / "zone" / "zone.mk"), CODETEAM_HOME=str(HERE.parent))
            subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=tree, env=env, capture_output=True)
            rec["cleaned"] = now()
            team.save_wo(rec)
