# diff_code_files: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def _blob(tree, sha: str) -> str | None:
    r = subprocess.run(["git", "-C", str(tree), "cat-file", "blob", sha], capture_output=True)
    if r.returncode:
        return None
    try:
        return r.stdout.decode()
    except UnicodeDecodeError:
        return None


def _comment_change(tree, meta: str, path: str) -> bool:
    """A raw diff row of a modified file, mode unchanged, in a language with a rule whose text without comments is
    the same on both sides."""
    old_mode, new_mode, old_sha, new_sha, status = meta[1:].split()
    if status != "M" or old_mode != new_mode:
        return False
    old, new = _blob(tree, old_sha), _blob(tree, new_sha)
    if old is None or new is None:
        return False
    text = code_text(path, old)
    return text is not None and text == code_text(path, new)


def diff_code_files(tree, base: str, head: str, doc_suffixes: Iterable[str]) -> tuple[list[str], list[str]] | None:
    """The files changed from base to head (commits or trees; merges included) and, among them, the code: every file
    that is neither a document nor a comment-only change (_comment_change). An added, deleted or renamed code file, or
    one the rule cannot read, is code (D412). None when git's raw diff fails."""
    raw = git(tree, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", base, head, check=False)
    if raw.returncode:
        return None
    fields = (getattr(raw, "stdout", "") or "").split("\0")
    rows = [(meta, path) for meta, path in zip(fields[0::2], fields[1::2]) if meta.startswith(":")]
    docs = tuple(doc_suffixes)
    return ([path for _, path in rows],
            [path for meta, path in rows if not path.endswith(docs) and not _comment_change(tree, meta, path)])
