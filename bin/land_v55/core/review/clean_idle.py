# clean_idle: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_idle(team):
    """A work order tree, or a zone folder (<team.root>/zwt/<zone>), with no commit and no edit for [land].idle_hours
    (6) gets `make zone-clean` once; it builds again through the caches when its lead or its zone's next build comes
    back. A v5.5 request folder (a record with "workspace") and a zone folder are judged by folder_last_activity (the
    newest of git's reading and jj's `@`), and are skipped quietly when neither can say; a folder whose edits neither
    reading sees can look older than it is, and the clean only removes build output, which rebuilds. Any other tree is
    judged by git_last_activity, and one git cannot read is skipped and told to the orchestrator once. A zone folder
    has no record: it is cleaned under its zone's ZIT lock taken without waiting, so never while its ZITs run, and
    skipped until the next pass while the lock is held."""
    limit = float(team.c("idle_hours", 6)) * 3600
    config = None
    for f in (team.dir / "wo").glob("*.json"):
        rec = _clean_idle_record(f)
        if rec is None:
            continue
        tree = Path(rec["tree"])
        if "workspace" in rec:
            config = config or jj_config(team)
            last = folder_last_activity(tree, config)
        else:
            last, failure = git_last_activity(tree)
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
        last = folder_last_activity(folder, config)
        if last is None:
            continue
        try:
            with codeteam_jj.zit_lock(team.repo, f"zone/{folder.name}", lock=try_exclusive):
                _clean_idle_make(folder, last, limit)
        except BlockingIOError:      # the zone's ZITs hold the lock: its build output is in use
            continue


def _clean_idle_make(tree, last, limit):
    """`make zone-clean` once in a folder idle past `limit` since `last` that holds build output; whether it ran."""
    if time.time() - last <= limit or not any((tree / d).exists() for d in BUILD_OUTPUT_DIRS):
        return False
    env = dict(os.environ, MAKEFILES=str(HERE.parent / "zone" / "zone.mk"), CODETEAM_HOME=str(HERE.parent))
    subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=tree, env=env, capture_output=True)
    return True
