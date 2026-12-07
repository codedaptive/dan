"""file_list: the paths a revision holds, read without touching the folder, for codeteam_jj.file_list."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def file_list(repo, rev, *, config, run=None, filesets=()) -> list[str]:
    """Return the paths rev holds, in the order the reader lists them, each as written in the revision.

    filesets are jj fileset expressions passed after -r (`root-glob:"*.txt"`); empty lists the whole revision.
    --ignore-working-copy keeps jj from snapshotting or updating the folder: a snapshot rewrites @ and can track new
    files. A failing jj raises JjError. Under history "ccwuji" the paths are read with `git ls-tree -r --name-only -z`
    (with -z git does not quote unusual paths), and a failing git raises JjError; ccwuji has no fileset read, so
    filesets given under ccwuji raise JjError before any process starts."""
    if host.history() == "ccwuji":
        if filesets:
            raise host.JjError(f"file_list {rev} with filesets {list(filesets)}: ccwuji has no fileset read")
        listing = host._git(["ls-tree", "-r", "--name-only", "-z", rev], repo, config, run).stdout
        return [path for path in listing.split("\0") if path]
    listing = host._jj(["--ignore-working-copy", "file", "list", "-r", rev, *filesets], repo, config, run).stdout
    return [path for path in listing.split("\n") if path]
