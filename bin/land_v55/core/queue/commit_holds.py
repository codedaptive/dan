# commit_holds: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def commit_holds(tree: str, rel: str) -> bool:
    """Whether the commit at HEAD of tree holds the repo path rel as a file (a blob, not a folder); False when it does
    not or git cannot answer (no HEAD, not a repository)."""
    return git(tree, "cat-file", "-t", f"HEAD:{rel}", check=False).stdout.strip() == "blob"
