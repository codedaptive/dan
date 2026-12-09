"""sparse_list: the paths a folder's sparse patterns check out, read without touching the folder, for
codeteam_jj.sparse_list."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def sparse_list(folder, *, config, run=None) -> tuple[str, ...]:
    """Return the folder's sparse paths in listed order, each without surrounding spaces or one trailing "/".

    --ignore-working-copy keeps jj from snapshotting or updating the folder: a snapshot rewrites @, can track new
    files, and with snapshot.auto-update-stale on can rewrite a stale folder. A failing jj raises JjError. Under
    history "ccwuji" git's core.sparseCheckout decides: "true" reads the paths with `git sparse-checkout list`; unset
    or any other value means the folder is not sparse and the answer is (".",), the whole tree. A failing git
    raises JjError."""
    if host.history() != "ccwuji":
        listing = host._jj(["--ignore-working-copy", "sparse", "list"], folder, config, run).stdout
    elif _git_sparse(folder, run):
        listing = host._git(["sparse-checkout", "list"], folder, config, run).stdout
    else:
        return (".",)
    return tuple(line.strip().removesuffix("/") for line in listing.splitlines() if line.strip())


def _git_sparse(folder, run) -> bool:
    # Not host._git: `git config --get` exits 1 for an unset key, which here means "not sparse", not a failure.
    try:
        result = (run or host.subprocess.run)([host.GIT, "config", "--get", "core.sparseCheckout"], cwd=str(folder),
                                              capture_output=True, text=True, stdin=host.subprocess.DEVNULL)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing program.
        if not host.Path(folder).is_dir():
            raise host.JjError(f"no folder at {folder}") from error
        raise host.JjError(f"{host.GIT} not found") from error
    if result.returncode not in (0, 1):
        raise host.JjError(f"git config --get core.sparseCheckout exited {result.returncode}: {result.stderr.strip()}")
    return result.returncode == 0 and result.stdout.strip() == "true"
