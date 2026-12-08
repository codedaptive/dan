"""add_request_folder: a request folder cut from its zone's folder, or under history "ccwuji" made by ccwuji, for
codeteam_jj.add_request_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_request_folder(repo, zone_folder, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a request folder from the zone's folder, holding only paths.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them. A
    landing-set member's merge parents are the zone's commit, then each partner zone's (SPEC v5.5 §17 step 2).
    Under history "ccwuji" the folder is made by `ccwuji folder request <zone> <name> <folder> --paths <paths...>` in
    repo, on ccwuji's own branch req/<zone>/<name>, with `--with <partner>` for each partner zone of a list in order;
    zone_folder and lock are not used.
    """
    if host.history() == "ccwuji":
        _ccwuji_request(repo, folder, name, [zone] if isinstance(zone, str) else zone, paths, config, run)
        return
    host._add_folder(repo, zone_folder, folder, name, zone, paths, config, run, lock)


def _ccwuji_request(repo, folder, name, zones, paths, config, run):
    host.ccwuji_require_version(repo, config=config, run=run)
    # codeteam's zone bookmarks are zone/<z>; ccwuji names the zone <z> (its branch is refs/heads/zone/<z>).
    own, *partners = [zone.removeprefix("zone/") for zone in zones]
    withs = [word for partner in partners for word in ("--with", partner)]
    host.codeteam_ccwuji(["folder", "request", own, name, str(folder), "--paths", *paths, *withs], repo,
                         config=config, run=run)
