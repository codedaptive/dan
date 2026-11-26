from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict, *, except_records: bool = False) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when it
    has none or the folder is gone. A new file never added is work too; with except_records (join, remove_joined,
    finish_ended_folders, remove_finished_v54_trees) a test record the zone tool wrote at the folder's root (an
    untracked root-level `.test-record*`, which the team's jj config keeps untracked) is not; without it
    (folder-remove) such a record still counts, so its folder stays. Git sees every file
    outside the sparse paths as deleted, so only changes inside them count. Both status columns count, except for
    the partner-merge delta in a folder whose record has "v55_set" (a landing set's request; SPEC v5.5 §17 step 2):
    sitting on its merge, its git HEAD is only the merge's first parent (the zone, or the request's last commit), so the
    partners' changes show as staged. A line changed in the index column alone is dropped there only when every one of
    its paths is in _partner_delta: a path a partner changed since its merge base with git HEAD, unless its index differs
    from the folder's jj working-copy commit (@, read without a snapshot: this check never folds a staged edit into it).
    A path only the member changed never enters that set, a path @ changes against its merged parents (an own edit jj
    has already folded into @) always counts, and a path both sides changed is dropped only when its index equals @: a
    staged edit of the member's own still counts. Paths are read NUL-separated, so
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
    """The staged paths that are the merge's partner side, given merge_parents (the zone commit, then the partner
    commits, then any departed partner's commit the folder still sits on): the union over each partner of the paths it
    changed since its merge base with git HEAD (a partner that is an ancestor of HEAD is its own base and adds nothing),
    minus the paths whose index differs from @, the folder's jj working-copy commit, and minus the paths @ changes
    against its merged parents (an own edit jj has already folded into @). A path only the own side changed never
    enters the set, so it always counts; a path both sides changed is dropped only when its index equals @ and @ does
    not change it. Nothing is dropped when @ cannot be read."""
    # The team's jj config is <root>/land/jj-config.toml (team.dir = <root>/land) and a request folder is
    # <root>/wo/<zone>/<wo>. --ignore-working-copy: a snapshot would rewrite @ and auto-track new files in a folder
    # folder-remove may keep.
    # One read gives @'s id, then each path @ changes against its merged parents, a rename's source and target both
    # (`diff --name-only` prints only the target). Template paths are repo-relative, as git's are in the folder. The
    # output is split on "\n" only: splitlines() also breaks at a form feed or U+2028, which a path can hold.
    try:
        at, *own = host.codeteam_jj._jj(
            ["--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T",
             'commit_id ++ "\\n" ++ self.diff().files().map(|f| f.source().path() ++ "\\n" ++ f.path() ++ "\\n")'
             '.join("")'],
            tree, host.Path(tree).parents[2] / "land" / "jj-config.toml", None).stdout.split("\n")
    except host.codeteam_jj.JjError:
        return set()
    delta = set()
    for partner in parents[1:]:
        delta |= _names(tree, host.git(tree, "merge-base", host.git(tree, "rev-parse", "HEAD").stdout.strip(),
                                       partner).stdout.strip(), partner)
    return delta - _names(tree, "--cached", at) - set(own)


def _names(tree, *revs: str) -> set[str]:
    """The paths `git diff` lists for revs, renames as a delete and an add."""
    return set(host.git(tree, "diff", "--name-only", "-z", "--no-renames", *revs).stdout.split("\0")) - {""}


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
