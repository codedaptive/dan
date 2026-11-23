"""add_request_folder: a request folder cut from its zone's folder, or under history "mr" made by mr, for
codeteam_jj.add_request_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a request folder from the zone's folder, holding only paths.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them. A
    landing-set member's merge parents are the zone's commit, then each partner zone's (SPEC v5.5 §17 step 2).
    Under history "mr" a single zone's folder is made by `mr folder request` in repo, on mr's own branch
    req/<zone>/<name>, and zone_folder and lock are not used; a list raises JjError before any process starts.
    """
    if host.history() == "mr":
        if not isinstance(zone, str):
            raise host.JjError(f"add_request_folder {name}: landing sets wait for Mortar G6/G7")
        _mr_request(repo, folder, name, zone, paths, config, run)
        return
    host._add_folder(repo, zone_folder, folder, name, zone, paths, config, run, lock)


def _mr_request(repo, folder, name, zone, paths, config, run):
    host.mr_require_version(repo, config=config, run=run)
    # codeteam's zone bookmarks are zone/<z>; mr names the zone <z> (its branch is refs/heads/zone/<z>).
    host.codeteam_mr(["folder", "request", zone.removeprefix("zone/"), name, str(folder), "--paths", *paths], repo,
                     config=config, run=run)
