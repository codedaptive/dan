"""The one way the harness runs git on a clone, a template or a cached repository: a git that starts no command of
the repository's or the user's choosing (no hook, no fsmonitor, no filter driver, no recursion into a submodule).

The harness runs git unsandboxed, in the setup process, on repositories it did not write all of: a source repo's
committed .gitattributes, a warm template's .git written by a sandboxed prerun (rr/warm.py), the user's global and
system config, a SwiftPM cache entry's config. Every git argv in rr/ and run.py is built here (tests/test_gitsafe.py
checks that statically), and each carries:

- SAFE_FLAGS: core.hooksPath=/dev/null (no hook runs, checkout's post-checkout among them), core.fsmonitor=false (no
  fsmonitor command starts), core.attributesFile=/dev/null (the user's global attributes file routes no path through
  a filter), submodule.recurse=false (a checkout does not recurse into a submodule even when the repository's config
  sets submodule.recurse=true).
- Per filter driver configured in any scope (filter_names), filter.<name>.smudge=, .clean= and .process= set empty
  and .required=false. Measured in preflight (git 2.53): hooksPath, fsmonitor and attributesFile stop hooks and
  fsmonitor but NOT filters. A smudge/clean/process driver named in a committed .gitattributes or in .git/info/attributes, with its
  command in any config, still runs on checkout and on status. An empty smudge/clean/process override disables it;
  required=false keeps a required driver from failing the checkout, so a filtered file is checked out as its blob
  bytes (an LFS-tracked file stays a pointer file).

Every -c comes before -C and the command, and git gives -c values precedence over every config file, the repo's
.git/config included.

Submodules: a submodule's own config (.git/modules/<name>/config) is not read for filter names, so the harness never
lets git enter one. submodule.recurse=false keeps checkout out of them; `git status` enters a populated submodule
whatever submodule.recurse says (to report it dirty), so rr/warm.py's status passes --ignore-submodules=all. The
other harness commands (rr/clone.py's init, fetch into a new empty repository, checkout, rev-list, ls-files,
cat-file; rr/warm.py's diff-index --cached, which compares gitlinks as commit ids; run.py's rev-parse and remote;
swiftpmcache's config --file) do not enter submodules.

Where git's repository and work tree are: this module leaves that to git's discovery from -C (or the cwd).
rr/warm.py, the one caller running git on a .git it did not write, checks that .git is a real folder with no
commondir file and no symlink inside it, names --git-dir and --work-tree itself, so core.worktree cannot move its
checkout, and passes --no-replace-objects (its _git and _check_git_dir).
"""
from __future__ import annotations

import subprocess

# PATH's git, the same binary production worktrees use.
GIT = "git"
SAFE_FLAGS = ("-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "core.attributesFile=/dev/null",
              "-c", "submodule.recurse=false")
_FILTER_PREFIX = "filter."
# filter_names(None)'s working directory: "/" is no repository (and no work tree holds it), so git's discovery finds
# none and the read covers global and system config only, whatever folder this process runs in.
_NO_REPO_CWD = "/"


def filter_names(repo=None) -> list[str]:
    """The names of every filter driver configured for `repo`, sorted and unique, read with `git <SAFE_FLAGS> -C repo
    config --null --get-regexp ^filter\\.` in this process's environment: every scope git reads for that repository
    (system, global, the repository's own config). With None, the same read without -C and with cwd "/", so no
    repository is discovered from this process's working directory: global and system config only. Reading config
    runs no command; includes are followed, so a driver defined in an included file is found.

    A key is filter.<name>.<var>; the name is everything between "filter." and the last dot (a name may hold dots).
    --null keeps a name holding spaces whole: each record is key, newline, value (no newline when the key has no
    value). A nonzero exit (no filter key at all, or `repo` not yet a repository, as before `git init`) gives []."""
    cmd = [GIT, *SAFE_FLAGS]
    if repo is not None:
        cmd += ["-C", str(repo)]
    cmd += ["config", "--null", "--get-regexp", r"^filter\."]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=_NO_REPO_CWD if repo is None else None)
    if res.returncode != 0:
        return []
    names = set()
    for record in res.stdout.split("\0"):
        key = record.split("\n", 1)[0]
        if not key.startswith(_FILTER_PREFIX):
            continue
        name = key[len(_FILTER_PREFIX):key.rfind(".")] if key.count(".") >= 2 else ""
        if name:
            names.add(name)
    return sorted(names)


def argv(repo, *args: str) -> list[str]:
    """[GIT, *SAFE_FLAGS, the four overrides per filter_names(repo), "-C", repo (left out when repo is None),
    *args].

    ValueError when a configured driver's name holds "=": git splits a -c at its first "=", so the override would set
    a different key and leave that driver on (measured: its smudge still ran). Refusing is the only safe answer."""
    flags: list[str] = []
    for name in filter_names(repo):
        if "=" in name:
            raise ValueError(f"filter driver {name!r} (repo {repo}) holds '=': no -c override can turn it off")
        flags += ["-c", f"filter.{name}.smudge=", "-c", f"filter.{name}.clean=", "-c", f"filter.{name}.process=",
                  "-c", f"filter.{name}.required=false"]
    where = [] if repo is None else ["-C", str(repo)]
    return [GIT, *SAFE_FLAGS, *flags, *where, *args]


def run(repo, *args: str, env=None, check: bool = False) -> subprocess.CompletedProcess:
    """Run argv(repo, *args) with captured text output. `env` replaces the environment of the git command itself
    (None: this process's); filter_names reads config in this process's environment, so an `env` that moves git's
    config files (GIT_CONFIG_GLOBAL, GIT_CONFIG_SYSTEM, HOME) would leave drivers of the moved-to config unread.
    CalledProcessError on a nonzero exit when `check`."""
    return subprocess.run(argv(repo, *args), env=env, check=check, capture_output=True, text=True)
