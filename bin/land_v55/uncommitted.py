from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when
    it has none or the folder is gone. A new file never added is work too. Git sees every file outside the sparse
    paths as deleted, so only changes inside them count. Both status columns count, except in a landing set member's
    folder (its record has "v55_set"; SPEC v5.5 §17 step 2): its git HEAD is only the first of its merge parents, so
    the partners' changes show as staged. There a line changed in the index column alone is dropped when, for each of
    its paths, the index holds a partner merge parent's version (`git diff --cached` against that partner does not
    list it); a staged edit of the member's own still counts. Paths are read NUL-separated, so they are compared
    unquoted, and a rename's line shows "<from> -> <to>". Unstripped: a line starts with its two status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    entries = [(xy, paths) for xy, paths in _status(tree) if host.in_sparse(paths[0], rec.get("paths") or ["."])]
    staged_only = rec.get("v55_set") and any(xy[1] == " " for xy, _ in entries)
    partner_diffs = [set(host.git(tree, "diff", "--cached", "--name-only", "-z", "--no-renames", commit)
                         .stdout.split("\0")) for commit in rec["merge_parents"][1:]] if staged_only else []
    return "\n".join(f"{xy} {' -> '.join(reversed(paths))}" for xy, paths in entries
                     if not (xy[1] == " " and all(any(p not in diff for diff in partner_diffs) for p in paths)))


def _status(tree) -> list[tuple[str, list[str]]]:
    """Each `git status --porcelain -z` entry as its two status columns and its paths, the destination first: a
    rename or copy carries its source path in the next field."""
    fields = host.git(tree, "status", "--porcelain", "-z", "--untracked-files=normal").stdout.split("\0")
    entries, i = [], 0
    while fields[i]:
        n = 2 if "R" in fields[i][:2] or "C" in fields[i][:2] else 1
        entries.append((fields[i][:2], [fields[i][3:], *fields[i + 1:i + n]]))
        i += n
    return entries
