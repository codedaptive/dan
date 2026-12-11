"""add_request_folder: a request folder made by ccwuji from its zone, for codeteam_jj.add_request_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, run=None, lock=None,
                       wait=True) -> None:
    """Make a request folder from the zone holding paths, with a folder standing for its files when paths hold every
    file the zone's tree has under it.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them. A
    landing-set member's merge parents are the zone's commit, then each partner zone's (SPEC v5.5 §17 step 2).
    The folder is made by `ccwuji folder request <zone> <name> <folder> --paths <paths...>` (the paths that fit one
    argv; see below) in repo, on ccwuji's own branch req/<zone>/<name>, with `--with <partner>` for each partner zone
    of a list in order; zone_folder and lock are not used.

    When paths do not fit one argv (_argv_batches gives more than one batch), `folder request` takes the first batch
    and each remaining path is added in order with its own `ccwuji need` in the folder. A need whose answer says
    "git could not be run" is run once more (a repeat need is safe: ccwuji answers already-done); when the repeat
    fails the same way, the folder is removed with `ccwuji folder remove <folder> --drop` in repo and JjError is raised
    naming the path, the folder and the git error, saying the folder was removed. If that remove fails too, the
    JjError names the path, the git error and the remove's error, and says the folder is still there. Any other
    need failure is not retried and raises JjError naming the path and saying the folder was made and holds the
    paths before it, so a caller can tell that from a failed `folder request`. Every such JjError carries the
    failed need's `answer`. wait is passed to `folder request` and to every need (codeteam_ccwuji: True waits out a
    held Wuji lock, False raises at the first refusal).

    For a single zone, paths are first collapsed against the zone's tree (one `git ls-tree` of zone as given; when
    that read fails, paths go as given): see _collapse. With partners there is no read.
    """
    host.ccwuji_require_version(repo, run=run)
    # codeteam's zone bookmarks are zone/<z>; ccwuji names the zone <z> (its branch is refs/heads/zone/<z>).
    own, *partners = [each.removeprefix("zone/") for each in ([zone] if isinstance(zone, str) else zone)]
    withs = [word for partner in partners for word in ("--with", partner)]
    if not partners:
        try:
            paths = _collapse(paths, host.file_list(repo, zone if isinstance(zone, str) else zone[0], run=run))
        except (host.JjError, OSError, ValueError):  # ValueError: a tree path git gives that is not UTF-8
            pass  # an unread tree only means the paths go uncollapsed
    first, *rest = host._argv_batches(paths) or [[]]
    # No codeteam lock is held here (lock is unused), so waiting on a held Wuji lock never holds one of codeteam's.
    host.codeteam_ccwuji(["folder", "request", own, name, str(folder), "--paths", *first, *withs], repo,
                         run=run, wait=wait)
    for path in (path for batch in rest for path in batch):
        _need(repo, folder, path, run=run, wait=wait)


def _collapse(paths, tree) -> list:
    """paths with every folder whose files in tree the paths all cover (a path covers a file equal to it or under
    it) standing in for them, the topmost such folder winning so a parent takes in its collapsed children; a path
    under a folder the paths list is dropped. Order is stable: a folder takes the place of its first listed member,
    and repeats go. Root files never collapse, and a path tree does not hold (no file at or under it) keeps its own
    place even under a collapsed folder. One pass over tree, so a list of thousands of paths over thousands of files
    stays cheap."""
    keys = {}
    for path in paths:
        keys.setdefault(path.rstrip("/"), path)
    tree, files, covered = set(tree), {}, {}
    for file in tree:
        parts = file.split("/")
        heads = ["/".join(parts[:end]) for end in range(1, len(parts))]
        hit = file in keys or any(head in keys for head in heads)
        for head in heads:
            files[head] = files.get(head, 0) + 1
            covered[head] = covered.get(head, 0) + hit
    full = {head for head, count in files.items() if covered[head] == count}
    kept = {}
    for key in keys:
        parts = key.split("/")
        held = key in files or key in tree
        # The topmost folder above (or at) key that is listed, or that collapses when tree holds key, replaces key.
        top = next(head for end in range(1, len(parts) + 1)
                   if (head := "/".join(parts[:end])) in keys or held and head in full)
        kept.setdefault(top, keys.get(top, top))
    return list(kept.values())


def _git_not_run(error) -> bool:
    return error.answer is not None and any("git could not be run" in line for line in error.answer.get("lines", ()))


def _need(repo, folder, path, *, run, wait) -> None:
    """Add path with `ccwuji need`, once more when git could not be run; raise JjError as add_request_folder says."""
    def need():
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_ccwuji(["need", path], folder, actor=None, run=run, wait=wait)
    try:
        try:
            need()
        except host.JjError as error:
            if not _git_not_run(error):
                raise
            need()
    except host.JjError as error:
        if _git_not_run(error):
            _remove_and_raise(repo, folder, path, error, run=run, wait=wait)
        raised = host.JjError(f"ccwuji need {path} failed after the folder {folder} was made; it holds the paths "
                              f"before {path}: {error}")
        raised.answer = error.answer
        raise raised from error


def _remove_and_raise(repo, folder, path, error, *, run, wait) -> None:
    """Remove the folder after git could not be run twice for path's need, and raise JjError saying so."""
    try:
        # By its folder path in repo, not host.remove_folder, which matches folders by name across zones. A give-up
        # always uses --drop, as SPEC v5.5 §5 step 4 does: ccwuji refuses a plain remove of a branch the zone has not
        # taken in (a cut with partners leaves one), and --drop keeps the branch's tip under refs/wuji/dropped/.
        host.codeteam_ccwuji(["folder", "remove", str(folder), "--drop"], repo, run=run, wait=wait)
    except host.JjError as removing:
        raised = host.JjError(f"ccwuji need {path} failed twice because git could not be run: {error}; removing the "
                              f"folder then failed: {removing}; the folder is still at {folder}")
    else:
        raised = host.JjError(f"ccwuji need {path} failed twice because git could not be run: {error}; the folder "
                              f"{folder} was removed")
    raised.answer = error.answer
    raise raised from error
