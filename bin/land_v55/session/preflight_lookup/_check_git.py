from __future__ import annotations

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_OutsideGit: type[Exception]
_Unusable: type[Exception]


def _check_git(worktree: str, run: _Runner) -> None:
    # Returns only when git says W is inside a work tree. Real git outside one: exit 128, "fatal: not a git
    # repository (or any of the parent directories): .git"; other 128s (dubious ownership) are no answer.
    rc, out, err = run(["git", "-C", worktree, "rev-parse", "--is-inside-work-tree"])
    if (rc == 0 and out.strip() == "false") or (rc != 0 and "not a git repository" in err):
        raise _OutsideGit
    if rc != 0:
        raise _Unusable(f"git rev-parse exited {rc}: {err.splitlines()[0] if err else ''}")
    if out.strip() != "true":
        raise _Unusable("git rev-parse gave no answer")
