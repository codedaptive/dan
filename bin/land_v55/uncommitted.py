from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when
    it has none or the folder is gone. A new file never added is work too. Git sees every file outside the sparse
    paths as deleted, so only changes inside them count. Unstripped: a line starts with its two status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    status = host.git(tree, "status", "--porcelain", "--untracked-files=normal").stdout
    return "\n".join(line for line in status.splitlines()
                     if host.in_sparse(line[3:].split(" -> ")[-1].strip('"'), rec.get("paths") or ["."]))
