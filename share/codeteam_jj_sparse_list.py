"""sparse_list: the paths a jj folder's sparse patterns check out, read without touching the folder, for
codeteam_jj.sparse_list."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def sparse_list(folder, *, config, run=None) -> tuple[str, ...]:
    """Return the folder's sparse paths in jj's order, each without surrounding spaces or one trailing "/".

    --ignore-working-copy keeps jj from snapshotting or updating the folder: a snapshot rewrites @, can track new
    files, and with snapshot.auto-update-stale on can rewrite a stale folder. A failing jj raises JjError."""
    return tuple(line.strip().removesuffix("/")
                 for line in host._jj(["--ignore-working-copy", "sparse", "list"], folder, config,
                                      run).stdout.splitlines()
                 if line.strip())
