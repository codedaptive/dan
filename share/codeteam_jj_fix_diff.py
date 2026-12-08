"""fix_diff: the diff of Kong's fix change against the squash commit he reviewed, for codeteam_jj.fix_diff."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fix_diff(cwd, reviewed, fix, *, config, run=None) -> str:
    """Return `jj diff --from reviewed --to fix`. With fix a change on top of reviewed, this is the text
    `jj interdiff --from reviewed --to <change>` prints once fix is folded into the change. Under history "ccwuji" it is
    `git diff reviewed <commit>`, with fix's commit from _ccwuji_commit. A failing jj or git raises JjError."""
    if not reviewed or not fix:
        raise ValueError("a reviewed commit and a fix revision are required")
    if host.history() == "ccwuji":
        return host._git(["diff", reviewed, host._ccwuji_commit(cwd, fix, config, run)[1]], cwd, config, run).stdout
    host.require_version(cwd, config=config, run=run)
    return host._jj(["diff", "--from", reviewed, "--to", fix], cwd, config, run).stdout
