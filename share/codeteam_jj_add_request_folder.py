"""add_request_folder: a request folder made by ccwuji from its zone, for codeteam_jj.add_request_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, config=None, run=None, lock=None,
                       wait=True) -> None:
    """Make a request folder from the zone, holding only paths.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them. A
    landing-set member's merge parents are the zone's commit, then each partner zone's (SPEC v5.5 §17 step 2).
    The folder is made by `ccwuji folder request <zone> <name> <folder> --paths <paths...>` (the paths that fit one
    argv; see below) in repo, on ccwuji's own branch req/<zone>/<name>, with `--with <partner>` for each partner zone
    of a list in order; zone_folder and lock are not used.

    When paths do not fit one argv (_argv_batches gives more than one batch), `folder request` takes the first batch
    and each remaining path is added in order with its own `ccwuji need` in the folder. A need that fails raises
    JjError carrying the failure's `answer`, naming the path and saying the folder was made and holds the paths
    before it, so a caller can tell that from a failed `folder request`. wait is passed to `folder request` and to
    every need (codeteam_ccwuji: True waits out a held Wuji lock, False raises at the first refusal).
    """
    host.ccwuji_require_version(repo, config=config, run=run)
    # codeteam's zone bookmarks are zone/<z>; ccwuji names the zone <z> (its branch is refs/heads/zone/<z>).
    own, *partners = [each.removeprefix("zone/") for each in ([zone] if isinstance(zone, str) else zone)]
    withs = [word for partner in partners for word in ("--with", partner)]
    first, *rest = host._argv_batches(paths) or [[]]
    # No codeteam lock is held here (lock is unused), so waiting on a held Wuji lock never holds one of codeteam's.
    host.codeteam_ccwuji(["folder", "request", own, name, str(folder), "--paths", *first, *withs], repo,
                         config=config, run=run, wait=wait)
    for path in (path for batch in rest for path in batch):
        try:
            # need is the request's own verb, so it carries no --actor.
            host.codeteam_ccwuji(["need", path], folder, config=config, actor=None, run=run, wait=wait)
        except host.JjError as error:
            raised = host.JjError(f"ccwuji need {path} failed after the folder {folder} was made; it holds the paths "
                                  f"before {path}: {error}")
            raised.answer = error.answer
            raise raised from error
