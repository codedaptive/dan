"""widen_folder: add the paths a folder's sparse set lacks, never removing one, for codeteam_jj.widen_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_folder(folder, paths, *, config, run=None) -> tuple[str, ...]:
    """Add to the folder's sparse set each of paths it lacks, in order, with one `sparse set`; return those added.
    Never removes a path. Paths compare stripped of spaces and a trailing "/", as sparse_list returns them. The
    current paths are read with sparse_list, which never snapshots, so a widen that adds nothing leaves the folder
    untouched (a snapshot rewrites @ and can track new files in a lead's live folder).

    Under history "mr" a folder with no .jj entry is an mr request folder: its paths are read with `git
    sparse-checkout list` and each missing one is added with its own `mr need`, in order. A folder with .jj stays
    on jj."""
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
    for path in missing:
        # need is the request's own verb, so it carries no --actor.
        host.codeteam_mr(["need", path], folder, config=config, actor=None, run=run)
    return missing
