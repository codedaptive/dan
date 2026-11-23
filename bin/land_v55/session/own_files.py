from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# Each commit's diff is against its auto-merged parents, so a merge commit lists only what was added inside it.
_FILES = 'self.diff().files().map(|e| e.path() ++ "\\n").join("")'


def own_files(tree: str, record: dict) -> list[str] | None:
    """The sorted files a landing-set member's own commits in tree change: those in ::@ that neither record's bookmark
    nor its merge partners (merge_parents[1:]) reach. None after printing why when jj log cannot start or exits
    non-zero."""
    # Not a range `jj diff`: across a partner merge it errors "Cannot diff revsets with gaps" or counts the partner's
    # commits. The revset shape of share/claude-hooks/zone_guard/own_changes.py, whose references differ after a join
    # (its cut base, not the bookmark), and the partner exclusion of bin/land_v55/set_join.py's `(<merge_parents>)..@-`. jj prints paths relative to its cwd, not to -R, so it runs in
    # the tree.
    references = "|".join([record["bookmark"], *record["merge_parents"][1:]])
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
