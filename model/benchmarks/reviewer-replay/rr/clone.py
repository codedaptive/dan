"""Leak-free clone of one reviewed commit, and the check that a clone cannot reach any answer commit.

Spec Rules, git door: after a reset to base the fix commit is still in the object store and on branches, so a run
gets a fresh repository that fetched only the reviewed head. `git fetch <sha>` over file:// transfers the head and
its ancestors and nothing else; no ref, remote or reflog in the clone names anything later.

Never `git clone --local/--shared` or alternates: those share the source's object store, where every later commit
is present. The source repo is only read (upload-pack over file://).
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from . import gitsafe


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    # Through rr/gitsafe.py: PATH's git with hooks, fsmonitor, the user's attributes file and every configured filter
    # driver off, so the checkout of a source's commit runs no command its .gitattributes or the user's config names
    # (the files hold the commit's blob bytes). GIT_TERMINAL_PROMPT=0: a fetch must fail, not wait for input. Config
    # is otherwise the caller's own, as in production worktrees.
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return gitsafe.run(repo, *args, env=env, check=check)


def make_clone(source_repo, sha: str, dest) -> None:
    """Make `dest` a repository holding `sha` checked out detached, and nothing reachable after it.

    Steps: `git init --template=` (no sample hooks, nothing from init.templateDir); fetch exactly `sha` from
    file://<source_repo> with --no-tags and --no-write-fetch-head, so no FETCH_HEAD names the fetched sha and the
    source; detached checkout; remove .git/logs (reflogs), and FETCH_HEAD as a backstop should one exist anyway.
    No remote is ever added. Raises CalledProcessError when git fails.
    """
    source = Path(source_repo).resolve()
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    _git(dest, "init", "-q", "--template=")
    _git(dest, "fetch", "-q", "--no-tags", "--no-write-fetch-head", f"file://{source}", sha)
    _git(dest, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", sha)
    fetch_head = dest / ".git" / "FETCH_HEAD"
    if fetch_head.exists():
        fetch_head.unlink()
    logs = dest / ".git" / "logs"
    if logs.exists():
        shutil.rmtree(logs)


def reachable_count(clone) -> int:
    """How many commits `git rev-list --all --reflog` lists in the clone (for the setup report)."""
    out = _git(Path(clone), "rev-list", "--all", "--reflog").stdout.split()
    return len(out)


def tracked_files(clone, prefix: str) -> list[str]:
    """`git ls-files -- <prefix>`: the checkout's tracked files under prefix, repo-relative."""
    return _git(Path(clone), "ls-files", "--", prefix).stdout.splitlines()


def has_object(clone, sha: str) -> bool:
    """`git cat-file -e`: whether the clone's object store holds `sha` at all, referenced or not."""
    return _git(Path(clone), "cat-file", "-e", f"{sha}^{{object}}", check=False).returncode == 0


def commit_times(repo) -> list[int]:
    """Committer times (unix seconds) of every commit `git rev-list --all --reflog` lists in `repo` (a work tree or
    a bare repository, such as a cargo git database)."""
    out = _git(Path(repo), "rev-list", "--all", "--reflog", "--timestamp").stdout.splitlines()
    return [int(line.split()[0]) for line in out if line.strip()]


def leak_check(clone, forbidden_shas) -> list[str]:
    """The forbidden SHAs the clone can reach, in the order given; an empty list means clean.

    A SHA counts as reached when `git rev-list --all --reflog` lists it (any ref, HEAD or reflog reaches it) or
    when `git cat-file -e` finds the object at all (present in the object store though unreferenced).
    """
    clone = Path(clone)
    reach = set(_git(clone, "rev-list", "--all", "--reflog").stdout.split())
    hits: list[str] = []
    for sha in forbidden_shas:
        if sha in hits:
            continue
        if sha in reach or has_object(clone, sha):
            hits.append(sha)
    return hits
