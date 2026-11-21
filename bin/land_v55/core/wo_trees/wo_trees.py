# The work order trees section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-4).
# Over 150 lines until land-4 splits it into one file per symbol: land-2 moved the section whole.

# ---------------------------------------------------------------- work order trees

def root_links(team, tree):
    """The manifest's [root_links] beside a tree (forge's Package.swift finds the CE SDK at ../mootx01-ce-sdk), as v1
    puts them beside every worktree."""
    parent = Path(tree).parent
    for name, target in (team.m.get("root_links") or {}).items():
        link = parent / name
        if not link.exists() and not link.is_symlink():
            parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(os.path.expanduser(target))


SKILLS_MARK = "# codeteam: team skills linked into a tracked .claude/skills"


def link_team_skills(tree, skills_home):
    """When the repo tracks its own .claude/skills (codegraph's fork: upstream's add-lang and agent-eval), the team's
    skills cannot be one link over the folder: each is linked into it by name, a name already there is left alone,
    and each link is kept out of git by the repo's info/exclude. A link git would still see (a .gitignore of the
    repo's un-ignores it) is removed again, never left to be committed. Returns (linked, refused) names. Never raises
    (2026-11-09: codegraph's sessions and work order trees had none of the team's skills)."""
    linked, refused = [], []
    try:
        d = Path(tree) / ".claude" / "skills"
        home = Path(skills_home)
        if not d.is_dir() or d.is_symlink() or not home.is_dir():
            return linked, refused
        names = [p.name for p in sorted(home.iterdir()) if p.is_dir() and not p.name.startswith(".")]
        todo = [n for n in names if not (d / n).exists() and not (d / n).is_symlink()]
        if not todo:
            return linked, refused
        gd = subprocess.run(["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, timeout=10).stdout.strip()
        if not gd:
            return linked, refused
        ex = Path(gd) / "info" / "exclude"
        ex.parent.mkdir(parents=True, exist_ok=True)
        text = ex.read_text() if ex.exists() else ""
        want = [f"/.claude/skills/{n}" for n in names if f"/.claude/skills/{n}\n" not in text]
        if want:
            if SKILLS_MARK not in text:
                text = text.rstrip("\n") + ("\n" if text.strip() else "") + SKILLS_MARK + "\n"
            ex.write_text(text + "".join(w + "\n" for w in want))
        for n in todo:
            (d / n).symlink_to(home / n)
            r = subprocess.run(["git", "-C", str(tree), "check-ignore", "-q", f".claude/skills/{n}"], timeout=10)
            if r.returncode == 0:
                linked.append(n)
            else:
                (d / n).unlink()
                refused.append(n)
    except (OSError, subprocess.SubprocessError):
        pass
    return linked, refused


def warm_clone(src, dest):
    for d in WARM_DIRS:
        s = Path(src) / d
        if s.is_dir() and not (Path(dest) / d).exists():
            subprocess.run(["cp", "-c", "-R", str(s), str(Path(dest) / d)], capture_output=True)


def cut_zone(team: Team, zone: str, wo: str, staff_as_orc: bool) -> str:
    """The zone a new work order is cut in; refuses an unknown zone and a work order that exists."""
    if staff_as_orc and zone not in team.zones:
        zone = "orc"                    # a staff session's work order (designer, Kong): the orchestrator's walls
    if zone not in team.zones and zone != "orc":
        die(f"unknown zone {zone}; zones: {', '.join(sorted(team.zones))}")
    if team.wo_file(wo).exists():
        die(f"work order {wo} exists")
    return zone


def cmd_wo_cut(team, a):
    """Off [land] v55, a git worktree and branch; on, a jj request folder (§3). Prints the path, its only stdout."""
    staff_as_orc = getattr(a, "staff_as_orc", False)
    if not team.v55:
        wo_cut_git(team, a.zone, a.wo, staff_as_orc)
        return
    zone = cut_zone(team, a.zone, a.wo, staff_as_orc)
    try:
        path = wo_cut_folder(team, zone, a.wo, getattr(a, "paths", None))
    except (codeteam_jj.JjError, ValueError) as e:
        die(f"wo-cut {a.wo}: {e}", 1)
    print(path)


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


def clear_stale_branch(team, branch: str, wo: str, path: Path) -> None:
    """A branch a cut left with no record and no tree (a checkout that died: moot #3887, 2026-11-11, the disk was
    full) holds nothing beyond integration: it is kept as refs/archive/wo/<wo> and removed, so the cut can go on.
    One with commits of its own, or with a tree, is refused by name."""
    tip = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if not tip:
        return
    on_integration = git(team.repo, "merge-base", "--is-ancestor", tip, team.integration, check=False).returncode == 0
    if path.exists() or not on_integration:
        die(f"branch {branch} exists with {'a tree at ' + str(path) if path.exists() else 'commits of its own'} and no "
            f"work order record; retire or rename it first (codeteam-land {team.manifest} wo-retire {wo}).")
    git(team.repo, "update-ref", f"refs/archive/wo/{wo}", tip)
    git(team.repo, "worktree", "prune", check=False)
    git(team.repo, "branch", "-D", branch)
    print(f"{wo}: an earlier cut left branch {branch} with nothing of its own; it is kept as refs/archive/wo/{wo} "
          "and cut again", file=sys.stderr)


def cmd_wo_pull(team, a):
    sys.exit(wo_pull(team, team.wo(a.wo)))


def wo_pull(team, rec):
    refuse_request_folder(rec, "wo-pull merges integration into git work order trees only")
    tree = rec["tree"]
    if out(tree, "status", "--porcelain", "--untracked-files=no"):
        die(f"{rec['wo']}: the tree has uncommitted changes; commit them first")
    r = git(tree, "merge", "--no-edit", "-q", team.integration, check=False)
    if r.returncode:
        print(f"{rec['wo']}: merging {team.integration} {merge_failure(tree, r)}\n"
              "Resolve it in the work order tree and commit, then queue it again.")
        return CONFLICT
    return 0
