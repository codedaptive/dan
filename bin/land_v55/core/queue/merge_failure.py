# merge_failure: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def merge_failure(tree: str | Path, result: subprocess.CompletedProcess) -> str:
    """Why a merge in a work order tree failed: its conflicted files, or, when there are none (git refused to start,
    say over a local change), git's own words. tessera #3945: an empty 'conflicts in:' list named nothing."""
    files = out(tree, "diff", "--name-only", "--diff-filter=U")
    if files:
        return f"conflicts in:\n{files}"
    said = "\n".join(f"  {line}" for line in f"{result.stderr or ''}\n{result.stdout or ''}".strip().splitlines()[-12:])
    return f"failed with no conflicted file; git said:\n{said or '  nothing'}"
