"""jj_seen_changes: the tracked changes and untracked files git reports in a sparse request folder that count for
zone-tool's clean check (which puts share/ on sys.path)."""

from codeteam_jj_git_noise import jj_git_noise


def jj_seen_changes(root, sparse: tuple[str, ...], untracked: list[str], git) -> tuple[list[str], list[str]]:
    """(tracked, untracked): the paths git status reports changed and the given untracked paths, less those
    jj_git_noise calls noise for these sparse paths, each in input order. git is called once, as
    git("status", ..., cwd=root), and returns its output."""
    # -z keeps each path whole after the 3-char status.
    return ([token[3:] for token in git(
                "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root).split("\0")
             if token and not jj_git_noise(token[3:], sparse, False)],
            [u for u in untracked if u and not jj_git_noise(u, sparse, True)])
