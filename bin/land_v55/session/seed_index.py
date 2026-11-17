from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def seed_index(worktree: str, run) -> str | None:
    """Run bin/codeteam-seed-index (beside this codeteam, not found through PATH) on worktree once, through run, which
    takes an argv and returns (exit code, stdout, stderr). Exit 0 returns None: the tree has an index now. Any other
    exit returns the reason: the script exits only 0 or 1 (its node step's 3 is mapped to 1), so every non-zero exit
    is a failure. The reason is its last non-blank stdout line, stripped, without the script's "<worktree>: " prefix;
    with no such line, "codeteam-seed-index exited <rc>", plus ": <first stderr line>" when stderr is not empty.
    The script also pins the tree in CodeGraph (best effort) and, when the tree has a .codegraph folder, excludes it
    from Time Machine, whether or not the seed succeeded."""
    rc, out, err = run([str(host.TOOL_DIR / "bin" / "codeteam-seed-index"), worktree])
    if rc == 0:
        return None
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    if lines:
        return lines[-1].removeprefix(f"{worktree}: ")
    return f"codeteam-seed-index exited {rc}" + (f": {err.splitlines()[0]}" if err else "")
