"""widen_folder: add the paths a folder's sparse set lacks, never removing one, for codeteam_jj.widen_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_folder(folder, paths, *, config, run=None) -> tuple[str, ...]:
    """Add to the folder's sparse set each of paths it lacks, in order, in batches of 200 per `sparse set --add`
    call; return those added. Never removes a path. A failing batch raises JjError; the earlier batches' paths stay
    added and none is removed, so the folder may hold part of the list. Paths compare stripped of surrounding
    whitespace and trailing "/" characters (missing_paths), as sparse_list returns them. The current paths are read
    with sparse_list, which never snapshots, so a widen that adds nothing leaves the folder untouched (a snapshot
    rewrites @ and can track new files in a lead's live folder).

    Under history "ccwuji" the folder's checked-out branch decides. On zone/<z> it runs `ccwuji folder refresh`, which
    sets the zone paths of ccwuji's config and brings the folder to the zone's tip; paths are not used and the return is
    the sparse paths the folder holds after that it did not before, in sparse_list's order. On req/<z>/<name> each
    missing path is added with its own `ccwuji need`, in order, so the widen lasts. On either branch a folder whose
    sparse set held ".", the whole tree, returns (), and on req/ runs no `ccwuji need`. On any other branch, or none,
    JjError names the folder and nothing runs after the branch read. A widen for one run uses widen_for_run, which
    records no need."""
    if host.history() == "ccwuji":
        return _ccwuji_widen(folder, paths, config, run)
    host.require_version(folder, config=config, run=run)
    have = set(host.sparse_list(folder, config=config, run=run))
    missing = host.missing_paths(paths, have)
    if missing:
        # In batches (creator hotfix 12-07, moot #25227/#25255): one call with every path of a whole-tree zone passed
        # the OS argument limit ("Argument list too long").
        for i in range(0, len(missing), 200):
            host._jj(["sparse", "set", *(arg for path in missing[i:i + 200] for arg in ("--add", path))], folder, config, run)
    return missing


def _ccwuji_widen(folder, paths, config, run):
    branch = host._git(["branch", "--show-current"], folder, config, run).stdout.strip()
    if branch.startswith("zone/"):
        before = set(host.sparse_list(folder, config=config, run=run))
        host.codeteam_ccwuji(["folder", "refresh", str(folder)], folder, config=config, run=run)
        return tuple(path for path in host.sparse_list(folder, config=config, run=run)
                     if "." not in before and path not in before)
    if not branch.startswith("req/"):
        raise host.JjError(f"widen_folder: {folder} is on {branch or 'no branch'}, neither a zone nor a request "
                           "folder")
    have = set(host.sparse_list(folder, config=config, run=run))
    missing = () if "." in have else host.missing_paths(paths, have)
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_ccwuji(["need", path], folder, config=config, actor=None, run=run)
    return missing
