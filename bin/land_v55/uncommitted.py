from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when
    it has none or the folder is gone. A new file never added is work too. Git sees every file outside the sparse
    paths as deleted, so only changes inside them count. Both status columns count, except in a landing set member's
    folder (its record has "v55_set"; SPEC v5.5 §17 step 2): its git HEAD is only the first of its merge parents, so
    the partners' changes show as staged, and a line changed in the index column alone is dropped there. Unstripped:
    a line starts with its two status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    status = host.git(tree, "status", "--porcelain", "--untracked-files=normal").stdout
    return "\n".join(line for line in status.splitlines()
                     if not (rec.get("v55_set") and line[1:2] == " ")
                     and host.in_sparse(line[3:].split(" -> ")[-1].strip('"'), rec.get("paths") or ["."]))
