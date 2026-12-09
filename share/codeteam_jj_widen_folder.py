"""widen_folder: add the paths a folder's sparse set lacks, never removing one, for codeteam_jj.widen_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_folder(folder, paths, *, config, run=None, wait=True) -> tuple[str, ...]:
    """Widen a ccwuji folder, never removing a path; the folder's checked-out branch decides how.

    On zone/<z> it runs `ccwuji folder refresh`, which sets the zone paths of ccwuji's config and brings the folder to
    the zone's tip; paths are not used and the return is the sparse paths the folder holds after that it did not
    before, in sparse_list's order. On req/<z>/<name> each path the sparse set lacks (missing_paths: compared stripped
    of surrounding whitespace and trailing "/") is added with its own `ccwuji need`, in order, so the widen lasts, and
    those are returned. On either branch a folder whose sparse set held ".", the whole tree, returns (), and on req/
    runs no `ccwuji need`. On any other branch, or none, JjError names the folder and nothing runs after the branch
    read. wait goes to each ccwuji call (`folder refresh`, each `need`): with wait True a refusal on a held Wuji lock
    is waited out (codeteam_ccwuji); with wait False it raises after one call. A widen for one run uses widen_for_run,
    which records no need."""
    branch = host._git(["branch", "--show-current"], folder, config, run).stdout.strip()
    if branch.startswith("zone/"):
        before = set(host.sparse_list(folder, config=config, run=run))
        host.codeteam_ccwuji(["folder", "refresh", str(folder)], folder, config=config, run=run, wait=wait)
        return tuple(path for path in host.sparse_list(folder, config=config, run=run)
                     if "." not in before and path not in before)
    if not branch.startswith("req/"):
        raise host.JjError(f"widen_folder: {folder} is on {branch or 'no branch'}, neither a zone nor a request "
                           "folder")
    have = set(host.sparse_list(folder, config=config, run=run))
    missing = () if "." in have else host.missing_paths(paths, have)
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_ccwuji(["need", path], folder, config=config, actor=None, run=run, wait=wait)
    return missing
