from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def uncommitted(rec: dict, *, except_records: bool = False) -> str:
    """The `git status --porcelain` lines of a request folder's uncommitted changes inside its sparse paths; "" when it
    has none or the folder is gone. A new file never added is work too; with except_records (join and remove_joined
    for a team without ccjin, finish_ended_folders, remove_finished_v54_trees) a test record the zone tool wrote at
    the folder's root (an untracked root-level `.test-record*`, which the team's jj config keeps untracked) is not;
    without it (folder-remove, and join and remove_joined for a team that runs ccjin) such a record inside the
    request's paths still counts, so its folder stays. Git sees every file
    outside the sparse paths as deleted, so only changes inside them count. Both status columns count, except for
    the partner-merge delta in a folder whose record has "v55_set" (a landing set's request; SPEC v5.5 §17 step 2):
    sitting on its merge, its git HEAD is only @'s first parent (the request's last commit), so the partners' changes
    show as staged. The partners are @'s other parents, read from jj without a snapshot, so a partner commit jj has
    rewritten since the join is the one compared. A line changed in the index column alone is dropped there only when
    every one of its paths is in _partner_delta: a path a partner changed since its merge base with git HEAD, unless
    its index differs from the folder's jj working-copy commit (@, read without a snapshot: this check never folds a
    staged edit into it).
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
    delta = _partner_delta(tree) \
        if rec.get("v55_set") and any(xy[1] == " " for xy, _ in entries) else set()
    return "\n".join(f"{xy} {' -> '.join(reversed(paths))}" for xy, paths in entries
                     if not (xy[1] == " " and set(paths) <= delta))


def _test_record(xy: str, path: str) -> bool:
    """Whether a status entry is an untracked test record at the folder's root."""
    return xy == "??" and path.startswith(".test-record") and "/" not in path


def _partner_delta(tree) -> set[str]:
    """The staged paths that are the merge's partner side. The partners are @'s parents after the first (the first
    is the one git HEAD names, the request's last commit), read from jj without a snapshot; it reads @, the folder's
    jj working-copy commit, the same way, and hands the rule to shared's partner_delta
    (share/codeteam_partner_delta.py, whose docstring states it). Nothing is dropped when @'s parents cannot be read,
    @ has fewer than two parents, or @ cannot be read."""
    # The team's jj config is <root>/land/jj-config.toml (team.dir = <root>/land) and a request folder is
    # <root>/wo/<zone>/<wo>. Only JJ_CONFIG is passed: team_jj_config takes it first, so no ambient JJ_CONFIG is read.
    # @ is read without a snapshot, since a snapshot would fold a staged own edit into @.
    env = {"JJ_CONFIG": str(host.Path(tree).parents[2] / "land" / "jj-config.toml")}
    parents = host.jj_at_parents(tree, env)
    if len(parents or ()) < 2:
        return set()
    read = host.jj_at_commit(tree, env)
    if read is None:
        return set()
    at, own = read
    return host.partner_delta(lambda *args, cwd: host.git(cwd, *args).stdout, tree,
                              host.git(tree, "rev-parse", "HEAD").stdout.strip(), parents[1:], at, own)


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
