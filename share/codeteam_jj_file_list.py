"""file_list: the paths a revision holds, read without touching the folder, for codeteam_jj.file_list."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def file_list(repo, rev, *, config=None, run=None, filesets=()) -> list[str]:
    """Return the paths rev holds, in the order `git ls-tree -r --name-only -z` lists them, each as written in the
    revision (with -z git does not quote unusual paths). A failing git raises JjError. There is no fileset read, so
    any filesets given raise JjError before any process starts."""
    if filesets:
        raise host.JjError(f"file_list {rev} with filesets {list(filesets)}: ccwuji has no fileset read")
    listing = host._git(["ls-tree", "-r", "--name-only", "-z", rev], repo, config, run).stdout
    return [path for path in listing.split("\0") if path]
