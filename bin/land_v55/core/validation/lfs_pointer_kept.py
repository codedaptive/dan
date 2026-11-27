# lfs_pointer_kept: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def lfs_pointer_kept(repo: Path, base: str, line: str) -> str | None:
    """The LFS pointer text committed at repo's git HEAD for the path of one uncommitted() line, when that line is only
    a smudged LFS file: an unstaged modification (" M") of one tracked path whose git check-attr filter is lfs, whose
    working file has the size and sha256 that pointer names, and whose blob at base is HEAD's, so the content is still
    current once the checkout is on base. None for any other line, and when anything cannot be read, so the line
    counts as changed."""
    path = line[3:]
    if line[:2] != " M":
        return None
    try:
        if git(repo, "check-attr", "-z", "filter", "--", path, check=False).stdout.split("\0")[2:3] != ["lfs"]:
            return None
        head = git(repo, "rev-parse", "-q", "--verify", f"HEAD:{path}", check=False).stdout.strip()
        if not head or git(repo, "rev-parse", "-q", "--verify", f"{base}:{path}", check=False).stdout.strip() != head:
            return None
        pointer = git(repo, "cat-file", "blob", head, check=False).stdout
        fields = dict(row.partition(" ")[::2] for row in pointer.splitlines())
        file = repo / path
        # The size first: a mismatch is decided without reading the file, and media files can be large.
        if file.stat().st_size != int(fields.get("size", "-1")):
            return None
        with file.open("rb") as content:
            digest = hashlib.file_digest(content, "sha256").hexdigest()
    except (OSError, ValueError):
        return None
    return pointer if fields.get("oid") == f"sha256:{digest}" else None
