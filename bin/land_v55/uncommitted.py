from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict, *, except_records: bool = False) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when it
    has none or the folder is gone. A new file never added is work too; with except_records (join) a test record the
    zone tool wrote at the folder's root (an untracked root-level `.test-record*`, which the team's jj config keeps
    untracked) is not; without it (folder removal) such a record still counts, so its folder stays. Git sees every file
    outside the sparse paths as deleted, so only changes inside them count. Both status columns count, except for
    the partner-merge delta in a landing set member's folder (its record has "v55_set"; SPEC v5.5 §17 step 2): sitting
    on its merge, its git HEAD is only the merge's first parent (the zone, or the request's last commit), so the
    partners' changes show as staged. A line changed in the index column alone is dropped there only when every one of
    its paths is in _partner_delta; a staged edit of the member's own still counts. Paths are read NUL-separated, so
    they are compared unquoted, and a rename's line shows "<from> -> <to>". Unstripped: a line starts with its two
    status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    entries = [(xy, paths) for xy, paths in _status(tree) if host.in_sparse(paths[0], rec.get("paths") or ["."])
               and not (except_records and _test_record(xy, paths[0]))]
    delta = _partner_delta(tree, rec["merge_parents"]) \
        if rec.get("v55_set") and any(xy[1] == " " for xy, _ in entries) else set()
    return "\n".join(f"{xy} {' -> '.join(reversed(paths))}" for xy, paths in entries
                     if not (xy[1] == " " and set(paths) <= delta))


def _test_record(xy: str, path: str) -> bool:
    """Whether a status entry is an untracked test record at the folder's root."""
    return xy == "??" and path.startswith(".test-record") and "/" not in path


def _partner_delta(tree, parents: list[str]) -> set[str]:
    """The paths whose index holds the merge's partner side, given merge_parents (the zone commit, then the partner
    commits). The own side is git HEAD. None unless no partner commit is an ancestor of HEAD (the folder sits on its
    merge, whose first parent is HEAD; once the member commits on the merge, HEAD contains the partners and nothing
    staged is theirs). Then each path some partner changed since its merge base with HEAD while HEAD did not, and
    whose index matches that partner. A path the own side changed is never the partners', and
    the partner's copy of an own path is its base version, so a staged own edit back to that version still counts.
    A staged change identical to a partner's own change on such a path (the same deletion, say) leaves the index
    byte-for-byte the clean merge, so it cannot be told apart and is dropped with the partners' delta."""
    head = host.git(tree, "rev-parse", "HEAD").stdout.strip()
    partners = parents[1:]
    if any(not host.git(tree, "merge-base", "--is-ancestor", partner, head, check=False).returncode
           for partner in partners):
        return set()
    delta = set()
    for partner in partners:
        base = host.git(tree, "merge-base", head, partner).stdout.strip()
        delta |= _names(tree, base, partner) - _names(tree, base, head) - _names(tree, "--cached", partner)
    return delta


def _names(tree, *revs: str) -> set[str]:
    """The paths `git diff` lists for revs, renames as a delete and an add."""
    return set(host.git(tree, "diff", "--name-only", "-z", "--no-renames", *revs).stdout.split("\0"))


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
