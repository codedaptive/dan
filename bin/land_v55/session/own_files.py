from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# Each commit's diff is against its auto-merged parents, so a merge commit lists only what was added inside it.
_FILES = 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'


def own_files(tree: str, record: dict) -> list[str] | None:
    """The files request tree changed on jj history: since its base, by jj diff; or, for a landing-set member (a record
    with a non-empty merge_parents), its own commits' files, sorted: those in ::@ that neither the base nor its merge
    partners (merge_parents[1:]) reach. The base is, once the record is joined, its zone_boundary, or its base when it
    has no zone_boundary key; before a join, its bookmark. None after printing why when jj cannot start or exits
    non-zero."""
    # A join moves the bookmark onto the request's last commit, so bookmark..@ would drop the joined work; after one,
    # land's zone_boundary bounds the request, and base stands in for a record written before zone_boundary was. The
    # rule of share/codeteam_own_files.py's _references.
    key = "bookmark" if "joined" not in record else "zone_boundary" if "zone_boundary" in record else "base"
    base = record[key]
    if not record.get("merge_parents"):
        return _jj_diff(tree, base)
    # Not a range `jj diff`: across a partner merge it errors "Cannot diff revsets with gaps" or counts the partner's
    # commits. The revset shape of share/claude-hooks/zone_guard/own_changes.py, and the partner exclusion of
    # bin/land_v55/set_join.py's `(<merge_parents>)..@-`. jj prints paths relative to its cwd, not to -R, so it runs
    # in the tree.
    references = "|".join([base, *record["merge_parents"][1:]])
    try:
        log = host.subprocess.run(["jj", "log", "-R", tree, "--no-graph", "-r", f"::@ ~ ::({references})",
                                   "-T", _FILES], capture_output=True, text=True, cwd=tree)
    except OSError as error:
        print(f"plan-check: jj log could not run in {tree}: {error}", file=host.sys.stderr)
        return None
    if log.returncode != 0:
        print(f"plan-check: jj log exited {log.returncode}: {(log.stderr.splitlines() or [''])[0]}",
              file=host.sys.stderr)
        return None
    return sorted({line for line in log.stdout.splitlines() if line})


def _jj_diff(tree: str, base: str) -> list[str] | None:
    """The names jj diff --name-only lists for base..@ in tree, or None after printing why when it cannot start or
    exits non-zero."""
    # jj prints names relative to its cwd, not to -R; the plan holds tree-relative names and plan-check may run from
    # another folder, so jj runs in the tree.
    try:
        diff = host.subprocess.run(["jj", "diff", "-R", tree, "-r", f"{base}..@", "--name-only"],
                                   capture_output=True, text=True, cwd=tree)
    except OSError as error:
        print(f"plan-check: jj diff could not run in {tree}: {error}", file=host.sys.stderr)
        return None
    if diff.returncode != 0:
        print(f"plan-check: jj diff exited {diff.returncode}: {(diff.stderr.splitlines() or [''])[0]}",
              file=host.sys.stderr)
        return None
    return [line for line in diff.stdout.splitlines() if line]
