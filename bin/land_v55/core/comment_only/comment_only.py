# comment_only: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def comment_only(tree, base: str, doc_suffixes: Iterable[str], head: str = "HEAD") -> bool:
    """Something changed from base to head (HEAD by default) and none of it is code by diff_code_files."""
    found = diff_code_files(tree, base, head, doc_suffixes)
    return found is not None and bool(found[0]) and not found[1]
