"""jj_seen_changes: the tracked changes and untracked files git reports in a colocated jj workspace that jj's
working copy sees, for zone-tool's clean check (which puts share/ on sys.path)."""

from codeteam_jj_git_noise import jj_git_noise


def jj_seen_changes(root, sparse: tuple[str, ...], untracked: list[str], git) -> tuple[list[str], list[str]]:
    """(tracked, untracked): the paths git status reports changed and the given untracked paths, less those
    jj_git_noise calls noise for these sparse paths. git is called once, as git(*args, cwd=root), and returns its
    output."""
    # -z keeps each path whole after the 3-char status.
    return ([p for p in (token[3:] for token in git(
        "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root).split("\0") if token)
        if not jj_git_noise(p, sparse, False)],
        [u for u in untracked if u and not jj_git_noise(u, sparse, True)])
