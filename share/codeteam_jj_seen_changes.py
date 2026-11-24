"""jj_seen_changes: the tracked changes and untracked files git reports in a colocated jj workspace that jj's
working copy sees, for zone-tool's clean check (which puts share/ on sys.path)."""

import os
import subprocess

from codeteam_jj_at_parents import jj_at_parents
from codeteam_jj_git_noise import jj_git_noise
from codeteam_partner_delta import partner_delta
from codeteam_set_member import set_member


def jj_seen_changes(root, sparse: tuple[str, ...], untracked: list[str], git) -> tuple[list[str], list[str]]:
    """(tracked, untracked): the paths git status reports changed and the given untracked paths, less those
    jj_git_noise calls noise for these sparse paths. git is called as git(*args, cwd=root) and returns its output.

    In a landing-set member's merge folder (land's record for it has v55_set; SPEC v5.5 §17), git HEAD is only @'s
    first parent and the index holds the merged tree, so the partners' files show as staged: an entry changed in
    the index column only is dropped when its path is in the partners' delta (partner_delta). A staged own edit,
    and a partner path also changed on disk, still count. A two-parent @ outside a set gets no such exemption: its
    partner files count. With no index-only entry, git is called once (status) and jj not at all; when the folder
    is no set member, @'s parents cannot be read, @ has one parent, or a git call of the delta step fails, nothing
    is dropped."""
    # -z keeps each path whole after the 3-char status; the two status columns are kept for the merge rule.
    entries = [(token[:2], token[3:]) for token in git(
        "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no", cwd=root).split("\0")
        if token and not jj_git_noise(token[3:], sparse, False)]
    delta = _merge_delta(root, git) if any(xy[1] == " " for xy, _ in entries) else set()
    return ([p for xy, p in entries if not (xy[1] == " " and p in delta)],
            [u for u in untracked if u and not jj_git_noise(u, sparse, True)])


def _merge_delta(root, git) -> set[str]:
    """The partners' delta of @'s merge in a landing-set member's folder, or the empty set when the folder is no
    set member (checked first, so no jj call is made for it), @ is no merge, or the delta cannot be read."""
    if not set_member(root, os.environ):
        return set()
    parents = jj_at_parents(root, os.environ)
    if len(parents or ()) < 2:
        return set()
    try:
        return partner_delta(git, root, git("rev-parse", "HEAD", cwd=root).strip(), parents[1:])
    except subprocess.CalledProcessError:
        return set()
