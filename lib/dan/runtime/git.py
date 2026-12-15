from __future__ import annotations

from dan.ports.proc import TextResult
from dan.runtime.output import Output

import sys
from pathlib import Path

from dan.paths.git import checkout_name, session_git_path
from dan.ports.session import RuntimePorts, Session


def checkout_of(ports: RuntimePorts, repo, branch):
    """The worktree that has `branch` checked out, or None.

    LIFTED lesson (_resolve_merge_workdir): a branch checked out in another
    worktree can only be moved inside that worktree; moving the ref from
    outside leaves that worktree's files and index behind the branch.
    """
    return checked_out_path(out(ports, repo, "worktree", "list", "--porcelain"), branch)


def checked_out_path(listing, branch):
    """Find a local branch in a Git porcelain worktree listing."""
    path = None
    for line in listing.splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line == f"branch refs/heads/{branch}":
            return Path(path)
    return None


def git(ports: RuntimePorts, repo, *args, check=True):
    r = ports.proc.capture(['git', '-C', str(repo), *map(str, args)], env=_git_env(ports))
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(map(str, args))} failed in {repo}:\n{r.stderr.strip()}")
    return r


def move_branch(ports: RuntimePorts, repo, branch, new, old):
    """Advance `branch` from `old` to `new` (new must descend from old)."""
    co = checkout_of(ports, repo, branch)
    if co:
        r = git(ports, co, "merge", "--ff-only", "-q", new, check=False)
        if r.returncode:
            sys.exit(f"{branch} is checked out at {co} and could not fast-forward:\n"
                     f"{r.stderr.strip()}\nNothing was changed.")
    else:
        git(ports, repo, "update-ref", f"refs/heads/{branch}", new, old)


def out(ports: RuntimePorts, repo, *args) -> str:
    return git(ports, repo, *args).stdout.strip()


def head_branch(ports: RuntimePorts, wt) -> str:
    """The branch a worktree is on, or "" when it is detached."""
    r = git(ports, wt, "symbolic-ref", "-q", "--short", "HEAD", check=False)
    return r.stdout.strip() if r.returncode == 0 else ""


def flat(ref: str) -> str:
    """A whole branch name as a folder part: develop/1.1.x -> develop_1.1.x."""
    return ref.replace("/", "_")


def _git_env(ports: RuntimePorts) -> dict:
    """LIFTED (wormhole/validation.py): environment for git subprocesses,
    with git-lfs reachable.

    mootx01-ee configures LFS hooks. The wormhole is launched from a shell
    whose PATH lacks /opt/homebrew/bin, so post-checkout and post-commit
    error on every replayed commit and the operation fails -- reported
    generically as "conflicts". That sent three approved tasks round the
    revalidation loop repeatedly.

    Of /opt/homebrew/bin and /usr/local/bin, those that are directories and
    are not on PATH are missing. With /opt/homebrew/bin already on PATH, the
    missing ones go right after its first occurrence; otherwise they are
    prepended as one block in that order, so Homebrew comes first. A directory already on PATH never moves, and
    nothing is added twice.
    """
    env = dict(ports.env)
    path = env.get("PATH", "")
    expanded = session_git_path(path, lambda p: ports.files.is_dir(Path(p)))
    if expanded != path:
        env["PATH"] = expanded
    return env


def is_dirty(ports: RuntimePorts, wt) -> bool:
    return bool(git(ports, wt, "status", "--porcelain", "--untracked-files=no").stdout.strip())


def clean_git_locks(session: Session, repo: Path):
    """LIFTED (micro-wormhole.py clean_git_locks): stale index.lock and
    HEAD.lock left by a crashed git process block every later command.
    Adapted: called only on worktrees codeteam created, and only locks
    older than five minutes are removed, so a running command keeps its lock.
    """
    ports = session.ports
    gd = Path(out(ports, repo, "rev-parse", "--absolute-git-dir"))
    for name in ("index.lock", "HEAD.lock"):
        p = gd / name
        if ports.files.exists(p) and ports.clock.now() - ports.files.info(p).mtime > 300:
            ports.files.remove(p)
            Output.say_line(session, f"cleaned stale lock {p}")


def common_dir(ports: RuntimePorts, path) -> Path:
    return Path(out(ports, path, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def short(ref: str) -> str:
    """The parent part of a worktree folder name: develop/1.1.x -> develop."""
    return ref.split("/")[0]


def repo_name_of(ports: RuntimePorts, repo) -> str:
    """The repo's own name: from its origin remote when it has one
    (git@host:org/moot-ee-bench.git -> moot-ee-bench), so renaming the folder a
    clone sits in never renames worktrees. Without a remote: mootx01-ee for
    .repos/mootx01-ee.git, the folder name for a normal clone."""
    url = git(ports, repo, "remote", "get-url", "origin", check=False).stdout.strip()
    return checkout_name(url, None if url else common_dir(ports, repo))


def commit_tree(ports: RuntimePorts, repo, tree, parents, message) -> str:
    args = ["commit-tree", tree]
    for p in parents:
        args += ["-p", p]
    args += ["-m", message]
    return out(ports, repo, *args)


def branch_exists(ports: RuntimePorts, repo, name) -> bool:
    return git(ports, repo, "rev-parse", "--verify", "--quiet",
               f"refs/heads/{name}", check=False).returncode == 0


def ref_exists(ports: RuntimePorts, repo, ref) -> bool:
    return git(ports, repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}",
               check=False).returncode == 0


def content_matches(base, tip, target, names):
    """The target holds the branch's version of every file changed since the fork."""
    if not base:
        return False
    changed = names(base, tip)
    return not changed or changed.isdisjoint(names(target, tip))


def git_error_line(result: TextResult) -> str:
    """The line of a failed git command's output that says why: its first fatal: line or rejected ref, else its first
    line, else its exit code (git ends with advice such as "and the repository exists.", which says nothing)."""
    lines = [line.strip() for line in (result.stderr or "").splitlines() if line.strip()]
    why = [line for line in lines if line.startswith("fatal:") or "rejected]" in line]
    return (why or lines or [f"exit {result.returncode}"])[0]


def worktree_records(out: str) -> list[dict]:
    """Read git worktree list --porcelain, including flags with no value."""
    trees, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line:
            if cur:
                trees.append(cur)
            cur = {}
        else:
            k, _, v = line.partition(" ")
            cur[k] = v or True
    return trees
