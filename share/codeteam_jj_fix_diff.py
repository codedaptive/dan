"""fix_diff: the diff of Kong's fix change against the squash commit he reviewed, for codeteam_jj.fix_diff."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_diff(cwd, reviewed, fix, *, config=None, run=None) -> str:
    """Return `git diff reviewed <commit>`, with fix's commit from _ccwuji_commit. A failing git raises JjError."""
    if not reviewed or not fix:
        raise ValueError("a reviewed commit and a fix revision are required")
    return host._git(["diff", reviewed, host._ccwuji_commit(cwd, fix, config, run)[1]], cwd, config, run).stdout
