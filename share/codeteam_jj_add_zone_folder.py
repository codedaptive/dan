"""add_zone_folder: a zone folder made by ccwuji, or the integration folder made by git, for
codeteam_jj.add_zone_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def add_zone_folder(repo, folder, name, zone, paths, *, config=None, run=None, lock=None, wait=True) -> None:
    """Make a folder at the zone's revision.

    A zone "zone/<z>" is made by `ccwuji folder zone <z>` in repo, on branch zone/<z> with the zone paths of ccwuji's
    config; any other single revision (the integration folder) is a full `git worktree add` on it; a list of
    revisions raises JjError before any process starts. name, paths and lock are not used.

    wait goes to both ccwuji calls (the version check and `folder zone`): with wait True a refusal on a held Wuji
    lock is waited out (codeteam_ccwuji); with wait False it raises after one call. The git worktree add takes none.
    """
    if not isinstance(zone, str):
        raise host.JjError(f"add_zone_folder {', '.join(zone)}: landing sets wait for Wuji G6/G7")
    if not zone.startswith("zone/"):
        host._git(["worktree", "add", str(folder), zone], repo, config, run)
        return
    host.ccwuji_require_version(repo, config=config, run=run, wait=wait)
    # codeteam's zone bookmarks are zone/<z>; ccwuji names the zone <z> (its branch is refs/heads/zone/<z>).
    host.codeteam_ccwuji(["folder", "zone", zone.removeprefix("zone/"), str(folder)], repo, config=config, run=run,
                         wait=wait)
