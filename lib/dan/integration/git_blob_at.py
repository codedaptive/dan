import os


def git_blob_at(tree, revision: str, path: str, ports) -> tuple[str | None, str | None]:
    """The text of the file `path` at `revision`, or None and why: "missing" or "unreadable"."""
    listing = ports.proc.run(["git", "--literal-pathspecs", "ls-tree", "-z", revision, "--", path],
                             cwd=str(tree), stdin=None)
    if listing.returncode:
        return None, "unreadable"
    for record in listing.stdout.split(b"\0"):
        entry, _, name = record.partition(b"\t")
        if name == os.fsencode(path) and entry.split()[1] == b"blob":
            blob = ports.proc.run(["git", "cat-file", "blob", entry.split()[2].decode()],
                                  cwd=str(tree), stdin=None)
            return (None, "unreadable") if blob.returncode else (blob.text(), None)
    return None, "missing"
