"""The run's own CARGO_HOME, `<run root>/cargo-home`, and the check on the git caches copied into it.

private_cargo_home copies the registry and git caches of a cargo folder (~/.cargo by default) in, copy-on-write, and
nothing else (not bin/, not config.toml). With CARGO_NET_OFFLINE=true (setup.run_env) cargo builds every third-party
crate from these sources; the profile refuses crates.io in any case.

No build output from another tree is copied into a run: not a cargo-target, not DerivedData. The worktrees that hold
one (the case's own, the lane's exchange worktree) built it after the reviewed head, so it can carry the later fix
compiled (test binaries, objects, dep-info naming the later sources), and none of it would be reused: cargo
fingerprints a registry crate by the path of its source, which lies under the run's CARGO_HOME, so a copied
third-party artifact compiles again (measured on a scratch crate: "Dirty itoa v1.0.18: the path to the source
changed"), and SwiftPM ties a build to its folder (codeteam zone/zone.mk:16-17). The run compiles the product cold,
in the clone, with one exception: a --warm run (rr/warm.py) starts from its case's warm template, whose clone holds
the build output of the head's own tests, made at the same paths, and whose CARGO_HOME comes with it in place of
private_cargo_home's copy. That output is no other tree's: the template's clone is a make_clone of the head.
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from .clone import commit_times, leak_check

# What private_cargo_home copies from the cargo folder: the registry (index, .crate files, extracted sources) and the
# git dependencies' databases and checkouts. Not bin/ (the rustup proxies are read in place, rr/sandbox.py
# HOME_READ_ALLOW) and not config.toml (on this machine it names codeteam's sccache wrapper as rustc-wrapper, which
# the run cannot read).
CARGO_HOME_COPIES = ("registry", "git")


@dataclass
class TreeCopy:
    name: str          # the folder copied (an entry of CARGO_HOME_COPIES)
    source: Path
    dest: Path
    size_kib: int      # `du -sk` of the source, -1 when du failed
    du_s: float
    copy_s: float


def _clone_tree(name: str, src: Path, dest: Path) -> TreeCopy:
    """`du -sk` then `cp -Rc` of src to dest (APFS clonefile: no data copied; each file keeps its mtime). dest must
    not exist in any form: a symlink there, dangling or not, is refused rather than copied through."""
    if os.path.lexists(dest):
        raise FileExistsError(f"{dest} exists; refusing to copy over it")
    t0 = time.monotonic()
    du = subprocess.run(["du", "-sk", str(src)], capture_output=True, text=True)
    du_s = time.monotonic() - t0
    size = int(du.stdout.split()[0]) if du.returncode == 0 and du.stdout.split() else -1
    t0 = time.monotonic()
    subprocess.run(["cp", "-Rc", str(src), str(dest)], check=True, capture_output=True, text=True)
    return TreeCopy(name, Path(src), Path(dest), size, du_s, time.monotonic() - t0)


def private_cargo_home(dest: Path, cargo_dir: Path) -> list[TreeCopy]:
    """Make the run's CARGO_HOME at `dest` (new, mode 0700) and `cp -Rc` into it each folder of CARGO_HOME_COPIES
    that `cargo_dir` holds as a real folder (a symlink there is not followed). Returns one TreeCopy per folder
    copied; a `cargo_dir` holding neither leaves CARGO_HOME empty."""
    dest = Path(dest)
    dest.mkdir(mode=0o700)
    out = []
    for name in CARGO_HOME_COPIES:
        src = Path(cargo_dir) / name
        if src.is_dir() and not src.is_symlink():
            out.append(_clone_tree(name, src, dest / name))
    return out


@dataclass
class GitCacheCheck:
    # (database folder name, commits `rev-list --all --reflog` lists, newest committer time or None, forbidden SHAs
    # the database holds by leak_check)
    databases: list[tuple[str, int, int | None, list[str]]] = field(default_factory=list)
    checkouts: int = 0
    newest_mtime: float | None = None    # newest modification time of any file under git/
    newest_path: str | None = None


def check_git_cache(cargo_home: Path, forbidden) -> GitCacheCheck:
    """What the run could read in <cargo_home>/git: git databases of whatever repos a build once fetched (on this
    machine, dry-run splits of the product repo) and their checkouts.

    Each database is checked with leak_check (forbidden SHAs reachable or present in the object store). The content
    is dated by file modification time, the same standard as the referenced files (setup.copy_referenced): cargo's
    checkout folders name commits their database may no longer hold, so git cannot date them, while every object,
    pack and checked-out file carries the time it was written, and cp -Rc keeps it. Folders are not dated: cp -Rc
    gives each copied folder the copy time. run.py refuses the run (leak) when a database holds a forbidden SHA or a
    file under git/ was modified at or after the review start."""
    out = GitCacheCheck()
    git = Path(cargo_home) / "git"
    if not git.is_dir():
        return out
    db_root = git / "db"
    if db_root.is_dir():
        for db in sorted(p for p in db_root.iterdir() if p.is_dir() and not p.is_symlink()):
            times = commit_times(db)
            out.databases.append((db.name, len(times), max(times) if times else None, leak_check(db, forbidden)))
    co_root = git / "checkouts"
    if co_root.is_dir():
        out.checkouts = sum(1 for p in co_root.glob("*/*") if p.is_dir())
    for dirpath, _dirnames, filenames in os.walk(git):
        for name in filenames:
            p = Path(dirpath) / name
            m = p.lstat().st_mtime
            if out.newest_mtime is None or m > out.newest_mtime:
                out.newest_mtime, out.newest_path = m, str(p)
    return out
