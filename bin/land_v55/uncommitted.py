from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when
    it has none or the folder is gone. A new file never added is work too. Git sees every file outside the sparse
    paths as deleted, so only changes inside them count. Only the work-tree column counts (with untracked files,
    `??`): jj keeps the git index at the folder's parent tree, so the index column shows no work of the lead's, and in
    a landing set member's folder (SPEC v5.5 §17 step 2), whose git HEAD is only the first of its merge parents, it
    shows the partners' changes as staged. Unstripped: a line starts with its two status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    status = host.git(tree, "status", "--porcelain", "--untracked-files=normal").stdout
    return "\n".join(line for line in status.splitlines()
                     if line[1:2] not in ("", " ")
                     and host.in_sparse(line[3:].split(" -> ")[-1].strip('"'), rec.get("paths") or ["."]))
