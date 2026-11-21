# wo_cut_git: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def wo_cut_git(team: Team, zone: str, wo: str, staff_as_orc: bool = False) -> Path:
    """A work order tree: a git worktree and branch wo/<zone>/<wo> from integration's tip. Prints its path."""
    zone = cut_zone(team, zone, wo, staff_as_orc)
    path = team.root / "wo" / zone / wo
    branch = f"wo/{zone}/{wo}"
    clear_stale_branch(team, branch, wo, path)
    root_links(team, path)
    git(team.repo, "worktree", "add", "-q", "-b", branch, str(path), team.integration)
    warm_itest(team.root, path, warm_clone)
    prepare(team, path)
    # Q-58 (D362): the build output the warm clone and prepare brought stays out of Time Machine; the hourly sweep
    # marks what the tree's builds make later.
    codeteam_tm.exclude(codeteam_tm.build_dirs(path))
    # The record first: a step after it that fails or is killed leaves a work order that can be retired, not a tree
    # nobody knows (moot, 2026-11-09: the index step ran past 120 s twice and left two unregistered AriaMcpKit trees).
    team.save_wo({"wo": wo, "zone": zone, "tree": str(path), "branch": branch, "cut": now(),
                  "base": out(team.repo, "rev-parse", team.integration)})
    seed = HERE / "codeteam-seed-index"
    if seed.exists() and team.c("seed_index", True):
        # The CodeGraph index is copied in the background when it takes more than a moment: wo-cut runs inside Claude
        # Code's WorktreeCreate hook, which gives up on a slow one ('Hook cancelled', tessera 2026-11-09).
        pr = subprocess.Popen([str(seed), str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              start_new_session=True)
        try:
            pr.wait(timeout=float(team.c("seed_wait_s", 20)))
        except subprocess.TimeoutExpired:
            pass
    _, refused = link_team_skills(path, team.root / "team" / "claude" / "skills")
    if refused:
        print(f"team skills not linked (the repo's .gitignore would show them): {', '.join(refused)}", file=sys.stderr)
    print(path)
    return path
