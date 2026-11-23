"""add_zone_folder: a zone folder at the zone's revision (or on a merge of a list of them), or under history "mr" a
folder made by mr or git, for codeteam_jj.add_zone_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_zone_folder(repo, folder, name, zone, paths, *, config, run=None, lock=None) -> None:
    """Make a zone folder at the zone's revision, holding only paths.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them.

    Under history "mr" a zone "zone/<z>" is made by `mr folder zone <z>` in repo, on branch zone/<z> with the zone
    paths of mr's config; any other single revision (the integration folder) is a full `git worktree add` on it;
    a list raises JjError before any process starts. name, paths and lock are not used there.
    """
    if host.history() == "mr":
        _mr_zone_folder(repo, folder, zone, config, run)
        return
    host._add_folder(repo, repo, folder, name, zone, paths, config, run, lock)


def _mr_zone_folder(repo, folder, zone, config, run):
    if not isinstance(zone, str):
        raise host.JjError(f"add_zone_folder {', '.join(zone)}: landing sets wait for Mortar G6/G7")
    if not zone.startswith("zone/"):
        host._git(["worktree", "add", str(folder), zone], repo, config, run)
        return
    host.mr_require_version(repo, config=config, run=run)
    # codeteam's zone bookmarks are zone/<z>; mr names the zone <z> (its branch is refs/heads/zone/<z>).
    host.codeteam_mr(["folder", "zone", zone.removeprefix("zone/"), str(folder)], repo, config=config, run=run)
