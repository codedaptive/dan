"""widen_folder: add the paths a folder's sparse set lacks, never removing one, for codeteam_jj.widen_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_folder(folder, paths, *, config, run=None) -> tuple[str, ...]:
    """Add to the folder's sparse set each of paths it lacks, in order, with one `sparse set`; return those added.
    Never removes a path. Paths compare stripped of spaces and a trailing "/", as sparse_list returns them. The
    current paths are read with sparse_list, which never snapshots, so a widen that adds nothing leaves the folder
    untouched (a snapshot rewrites @ and can track new files in a lead's live folder).

    Under history "mr" the folder's checked-out branch decides. On zone/<z> it runs `mr folder refresh`, which sets
    the zone paths of mr's config and brings the folder to the zone's tip; paths are not used and the return is the
    sparse paths the folder holds after that it did not before, in sparse_list's order. On req/<z>/<name> each
    missing path is added with its own `mr need`, in order. On any other branch, or none, JjError names the folder
    and nothing runs after the branch read."""
    if host.history() == "mr":
        return _mr_widen(folder, paths, config, run)
    host.require_version(folder, config=config, run=run)
    have = set(host.sparse_list(folder, config=config, run=run))
    missing = _missing(paths, have)
    if missing:
        host._jj(["sparse", "set", *(arg for path in missing for arg in ("--add", path))], folder, config, run)
    return missing


def _missing(paths, have):
    return tuple(p for p in (path.strip().rstrip("/") for path in paths) if p not in have)


def _mr_widen(folder, paths, config, run):
    branch = host._git(["branch", "--show-current"], folder, config, run).stdout.strip()
    if branch.startswith("zone/"):
        before = set(host.sparse_list(folder, config=config, run=run))
        host.codeteam_mr(["folder", "refresh", str(folder)], folder, config=config, run=run)
        return tuple(path for path in host.sparse_list(folder, config=config, run=run) if path not in before)
    if not branch.startswith("req/"):
        raise host.JjError(f"widen_folder: {folder} is on {branch or 'no branch'}, neither a zone nor a request "
                           "folder")
    missing = _missing(paths, set(host.sparse_list(folder, config=config, run=run)))
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_mr(["need", path], folder, config=config, actor=None, run=run)
    return missing
