"""_add_folder: a jj workspace at a revision, or on a new merge of a list of revisions, holding only its sparse
paths, made under the folder lock, for codeteam_jj._add_folder."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _add_folder(repo, cwd, folder, name, zone, paths, config, run, lock):
    repo = host.Path(repo)
    revisions = [zone] if isinstance(zone, str) else list(zone)
    if not revisions:
        raise ValueError("a folder needs at least one revision")
    if not paths:
        raise ValueError("a folder needs at least one sparse path")
    if not name:
        raise ValueError("a folder name is required")
    host._jj_dir(repo)
    host.require_version(repo, config=config, run=run)
    # §4.1: folders are made one at a time; the lock covers the add and its sparse set.
    with (lock or host._exclusive)(repo / ".jj" / host.LOCK_NAME):
        # jj makes the workspace's working copy on a new merge when given more than one -r.
        host._jj(["workspace", "add", str(folder), "--name", name,
                  *(arg for revision in revisions for arg in ("-r", revision)), "--sparse-patterns", "empty"],
                 cwd, config, run)
        host._jj(["sparse", "set", *(arg for path in paths for arg in ("--add", path))], folder, config, run)
