"""widen_folder: add the paths a folder's sparse set lacks, never removing one, for codeteam_jj.widen_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_folder(folder, paths, *, config, run=None) -> tuple[str, ...]:
    """Add to the folder's sparse set each of paths it lacks, in order, with one `sparse set`; return those added.
    Never removes a path. Paths compare stripped of spaces and a trailing "/", as sparse_list returns them. The
    current paths are read with sparse_list, which never snapshots, so a widen that adds nothing leaves the folder
    untouched (a snapshot rewrites @ and can track new files in a lead's live folder).

    Under history "mr" a folder with no .jj entry has its paths read with `git sparse-checkout list`; when none is
    missing it returns () with no further read and no mr call. Otherwise its HEAD is read, and when HEAD is a request
    branch (refs/heads/req/<zone>/<request>) each missing path is added with its own `mr need`, in order. Any other
    folder with no .jj whose HEAD is a branch that is not a request branch, such as a zone folder, raises JjError
    naming gap G1 before any mr call, as mr refuses `need` outside a request folder; a folder with a detached HEAD
    raises git's JjError instead. A folder with .jj stays on jj."""
    if host.history() == "mr" and not (host.Path(folder) / ".jj").exists():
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
    listing = host._git(["sparse-checkout", "list"], folder, config, run).stdout
    missing = _missing(paths, {line.strip().rstrip("/") for line in listing.splitlines()})
    if not missing:
        return missing
    head = host._git(["symbolic-ref", "HEAD"], folder, config, run).stdout.strip()
    if not head.startswith("refs/heads/req/"):
        raise host.JjError(f"{folder} is on {head}, not a request branch: a zone folder is not widened under mr "
                           "until gap G1 (mr folder refresh) is switched")
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_mr(["need", path], folder, config=config, actor=None, run=run)
    return missing
