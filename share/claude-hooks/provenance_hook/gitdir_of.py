import os

from provenance_hook.git import git


def gitdir_of(path):
    d = path if os.path.isdir(path) else os.path.dirname(path) or "."
    while d and not os.path.isdir(d):
        d = os.path.dirname(d)
    return git(d, "rev-parse", "--absolute-git-dir"), git(d, "rev-parse", "--show-toplevel")
