from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict, *, except_records: bool = False) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when it
    has none or the folder is gone. A new file never added is work too; with except_records (join and remove_joined
    for a team without ccjin, finish_ended_folders, remove_finished_v54_trees) a test record the zone tool wrote at
    the folder's root (an untracked root-level `.test-record*`) is not; without it (folder-remove, and join and
    remove_joined for a team that runs ccjin) such a record inside the request's paths still counts, so its folder
    stays. Git sees every file outside the sparse paths as deleted, so only changes inside them count; both status
    columns count. Paths are read NUL-separated, so they are compared unquoted, and a rename's line shows
    "<from> -> <to>". Unstripped: a line starts with its two status columns."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir():
        return ""
    return "\n".join(f"{xy} {' -> '.join(reversed(paths))}" for xy, paths in _status(tree)
                     if host.in_sparse(paths[0], rec.get("paths") or ["."])
                     and not (except_records and _test_record(xy, paths[0])))


def _test_record(xy: str, path: str) -> bool:
    """Whether a status entry is an untracked test record at the folder's root."""
    return xy == "??" and path.startswith(".test-record") and "/" not in path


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
