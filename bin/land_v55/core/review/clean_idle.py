# clean_idle: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_idle(team):
    """A work order tree, or a zone folder (<team.root>/zwt/<zone>), with no commit and no edit for [land].idle_hours
    (6) gets `make zone-clean` once; it builds again through the caches when its lead or its zone's next build comes
    back. A v5.5 request folder (a record with "workspace") and a zone folder are judged by the newest of git's
    reading and jj's `@`, and are skipped quietly when neither can say; any other tree git cannot read is skipped and
    told to the orchestrator once. A zone folder has no record: it is cleaned under its zone's ZIT lock taken without
    waiting, so never while its ZITs run, and skipped until the next pass while the lock is held."""
    limit = float(team.c("idle_hours", 6)) * 3600
    config = None
    for f in (team.dir / "wo").glob("*.json"):
        rec = _clean_idle_record(f)
        if rec is None:
            continue
        tree = Path(rec["tree"])
        if "workspace" in rec:
            config = config or jj_config(team)
            last = _clean_idle_newest(tree, config)
        else:
            last, failure = _clean_idle_git_last(tree)
            if last is None:
                _clean_idle_note_not_git(team, rec, f, tree, failure)
        if last is not None:
            _clean_idle_if_idle(team, rec, tree, last, limit)
    _clean_idle_zone_folders(team, limit, config)


def _clean_idle_record(f):
    """The live, not yet cleaned work order record in `f` whose tree exists, or None."""
    if f.name.endswith((".landed.json", ".retired.json")):
        return None
    try:
        rec = json.loads(f.read_text())
    except (FileNotFoundError, ValueError):      # landed or retired since the listing, or being written (D442)
        return None
    return None if rec.get("cleaned") or not Path(rec["tree"]).is_dir() else rec


def _clean_idle_git_last(tree):
    """(epoch seconds of the tree's newest commit or edit, None) as git reads it, or (None, git's error) when git
    cannot read the tree. Writes nothing."""
    head = git(tree, "log", "-1", "--format=%ct", check=False)
    if head.returncode:
        return None, (head.stderr or head.stdout).strip()[:160]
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
    return max(last, newest), None


def _clean_idle_jj_last(tree, config):
    """Epoch seconds of the request folder's `@` committer time, or None when jj cannot say."""
    # --ignore-working-copy: an hourly housekeeping pass must not snapshot a lead's working copy (that would
    # auto-track unignored build output into the lead's change, walk the tree as in problem 27, and fail on a stale
    # workspace). The edits jj has not snapshotted are covered by git's reading where git can read the folder (up to
    # its first 5000 changed paths); where it cannot, such a folder can look older than it is, and the clean only
    # removes build output, which rebuilds.
    try:
        out = codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", "@",
                               "-T", 'committer.timestamp().format("%s")'], tree, config, None).stdout
    except codeteam_jj.JjError:
        return None
    return float(out.strip() or 0)


def _clean_idle_note_not_git(team, rec, f, tree, failure):
    """Tell the orchestrator once that a work order's tree is not a git work tree (codeteam-jj #4406, D497: a folder
    left holding only .codegraph/ made the git call end queue-run, and launchd restarted it into the same exit)."""
    if rec.get("not_a_git_tree"):
        return
    rec["not_a_git_tree"] = now()
    team.save_wo(rec)
    team.notify(team.c("orchestrator", "orc"), "NOTE",
                f"Work order {rec.get('wo', f.stem)}: its tree {tree} is not a git work tree ({failure}), so the "
                "landing runner's idle clean skips it. Move the folder aside, or retire the work order.")


def _clean_idle_if_idle(team, rec, tree, last, limit):
    """Clean a work order's tree when it is due, and record it."""
    if _clean_idle_make(tree, last, limit):
        rec["cleaned"] = now()
        team.save_wo(rec)


def _clean_idle_zone_folders(team, limit, config):
    """Clean each zone folder that is due, under its zone's ZIT lock taken without waiting."""
    zones = team.root / "zwt"
    if not zones.is_dir():
        return
    for folder in (p for p in zones.iterdir() if p.is_dir()):
        config = config or jj_config(team)
        last = _clean_idle_newest(folder, config)
        if last is None:
            continue
        try:
            with codeteam_jj.zit_lock(team.repo, f"zone/{folder.name}", lock=try_exclusive):
                _clean_idle_make(folder, last, limit)
        except BlockingIOError:      # the zone's ZITs hold the lock: its build output is in use
            continue


def _clean_idle_newest(tree, config):
    """The newer of git's and jj's readings of the folder, or None when neither can say."""
    return max((t for t in (_clean_idle_git_last(tree)[0], _clean_idle_jj_last(tree, config)) if t is not None),
               default=None)


def _clean_idle_make(tree, last, limit):
    """`make zone-clean` once in a folder idle past `limit` since `last` that holds build output; whether it ran."""
    if time.time() - last <= limit or not any((tree / d).exists() for d in BUILD_OUTPUT_DIRS):
        return False
    env = dict(os.environ, MAKEFILES=str(HERE.parent / "zone" / "zone.mk"), CODETEAM_HOME=str(HERE.parent))
    subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=tree, env=env, capture_output=True)
    return True
