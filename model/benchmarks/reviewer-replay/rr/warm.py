"""Warm builds: a case's clone and CARGO_HOME saved after one pre-run of the zone's tests at head, and restored into
later runs of the same case (README.md "Warm builds", DESIGN.md "Library contract").

A cold run compiles the product inside its time cap. A warm template moves that cost out of the run: `run.py
--prerun-save DIR` sets a case up as usual, runs the zone's tests at head under the run's sandbox and environment
(zone_test_command; no model, no token), then moves the clone and CARGO_HOME into DIR (prerun_save). `run.py --warm
DIR` copies them back (restore) instead of cloning and copying the cargo caches.

The build output is reused only at the paths it was built at: cargo fingerprints a registry crate by the path of its
source (under CARGO_HOME) and SwiftPM ties a build to its folder (codeteam zone/zone.mk:16-17). So both modes use
stable_root, the fixed run root `<run base>/rr-<case id>`, and restore copies the trees to those same paths. The
template's build output is the head's own: the clone was made from the head alone (rr/clone.py make_clone, leak
checked) and nothing but the head's tests ran in it besides the setup's own writes (the referenced files, checked by
copy_referenced at prerun time; .claude/ removed), so it carries no later commit compiled.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
from pathlib import Path

from . import gitsafe
from . import setup as S
from .timecap import run_capped

CP = "/bin/cp"
# The template's folder names, beside its prerun.log and status.json.
CLONE_DIR = "clone"
CARGO_DIR = "cargo-home"
STATUS_FILE = "status.json"
LOG_FILE = "prerun.log"
# The line zone_test_command's shell prints last; prerun_save reads the two exit codes from it. The shell's exit status
# is the final `echo`'s (always 0 unless capped), so `returncode` says nothing about the tests; the two exit codes come
# from this line instead. The last match is taken because the shell prints it after all test output.
_EXIT_LINE = re.compile(rb"prerun exit swift=(\d+) rust=(\d+)")


def stable_root(run_base, case_id: str) -> Path:
    """Create and return `<run_base>/rr-<case_id>`, the same path for every warm run of the case, so build output
    made there is valid when restored there. Refused (SetupError) inside model/benchmarks or ~/devlop before anything
    is made; FileExistsError while another run of the case holds the path (one run per case at a time)."""
    root = Path(run_base) / f"rr-{case_id}"
    S.check_run_root(root)
    root.mkdir(parents=True)
    return root


def zone_test_command(zone: str) -> str:
    """The pre-run's shell command, run in the clone: the zone's tests (`make test-one DIR=<zone>`), then the Rust
    port's when `<zone>/rust` exists, then one line `prerun exit swift=<a> rust=<b>` with both exit codes (b is 0 when
    there is no Rust port). Both run whatever the first returned, so one failing port still warms the other."""
    z = shlex.quote(zone)
    return (f"make --no-print-directory test-one DIR={z}; a=$?; "
            f"if [ -d {z}/rust ]; then make --no-print-directory test-one "
            f"DIR={z}/rust; b=$?; else b=0; fi; echo \"prerun exit swift=$a rust=$b\"")


def prerun_save(dst, argv, clone, cargo_home, env, cap_s: float, meta: dict) -> dict:
    """Run `argv` once (run_capped, cwd the clone, `env`, cap `cap_s`) with its output in `<dst>/prerun.log`, then
    make `dst` the case's warm template: remove `<clone>/.claude` (the agent setup installs its own on each run),
    move the clone to `<dst>/clone` and `cargo_home` to `<dst>/cargo-home`, and write `<dst>/status.json`: status,
    returncode and elapsed_s of the run, swift_rc and rust_rc from the log's last "prerun exit" line (None when it
    has none, as after a timeout), and `meta` (case, head, zone). Returns that dict.

    `dst` is made here: FileExistsError when it exists, so a template is never written over. The moves are renames,
    so `dst` must be on the run root's volume (the APFS volume cp -c needs anyway)."""
    dst = Path(dst)
    clone = Path(clone)
    dst.mkdir(parents=True)
    log = dst / LOG_FILE
    with open(log, "wb") as lf:
        res = run_capped(argv, cap_s, cwd=clone, env=env, stdout=lf, stderr=lf)
    shutil.rmtree(clone / ".claude", ignore_errors=True)
    os.rename(clone, dst / CLONE_DIR)
    os.rename(cargo_home, dst / CARGO_DIR)
    found = _EXIT_LINE.findall(log.read_bytes())
    swift_rc, rust_rc = (int(found[-1][0]), int(found[-1][1])) if found else (None, None)
    status = {"status": res.status, "returncode": res.returncode, "elapsed_s": res.elapsed_s,
              "swift_rc": swift_rc, "rust_rc": rust_rc, **meta}
    (dst / STATUS_FILE).write_text(json.dumps(status) + "\n")
    return status


def _copy(src: Path, dest: Path) -> None:
    """`cp -Rpc src dest`: a copy-on-write clone that keeps modes and mtimes (cargo and SwiftPM judge build output
    fresh by mtime). dest must not exist, so cp makes it rather than copying src into it."""
    if os.path.lexists(dest):
        raise FileExistsError(f"{dest} exists")
    res = subprocess.run([CP, "-Rpc", str(src), str(dest)], capture_output=True, text=True)
    if res.returncode != 0:
        raise S.SetupError(f"copying the warm template {src} to {dest} failed (cp exit {res.returncode}): "
                           f"{res.stderr.strip()}")


def _git(clone: Path, *args: str) -> subprocess.CompletedProcess:
    # The template's .git was written by the prerun, whose sandboxed product tests could write anything in the clone,
    # .git/config, .git/hooks and .git/info/attributes included; restore runs git on it unsandboxed, in the setup
    # process. rr/gitsafe.py turns off every hook, the fsmonitor, the user's attributes file, submodule recursion and
    # every filter driver configured in any scope (the template's .git/config among them), so the reset and status
    # run nothing but git and the tracked files come back as HEAD's blob bytes. --git-dir and --work-tree (global
    # options, after gitsafe's -C, before the command) pin both to the clone: --work-tree takes precedence over a
    # core.worktree in the template's config (measured, git 2.53), so the checkout cannot write into the folder that
    # names. --no-replace-objects: git ignores refs/replace/*, which the template could hold to swap HEAD's commit
    # (or any tree or blob) for another, so the reset and both checks use HEAD's own objects. `clone` is absolute
    # (restore makes it so): a relative --git-dir/--work-tree would be resolved again inside -C's folder.
    # _check_git_dir has already refused a .git that is not a real folder, holds a commondir file or holds a symlink.
    return gitsafe.run(clone, "--no-replace-objects", f"--git-dir={clone}/.git", f"--work-tree={clone}", *args)


def _check_git_dir(clone: Path) -> None:
    """SetupError unless `<clone>/.git` is a real folder (lstat: not a symlink, not a `gitdir:` file) holding no
    `commondir` entry and no symlink anywhere below it.

    A symlink or a gitdir file as .git would point git at another repository, whose index and work tree the reset
    would then write. A commondir file is honoured under --git-dir too (measured, git 2.53): config, refs and objects
    come from the folder it names, and the checkout writes that repository's files into the clone. A symlink inside
    .git (index, config, HEAD, a refs folder, an object) makes git read, and for a file it rewrites through a lock
    file, write, wherever the link points. The walk (os.walk, followlinks=False, so a linked folder is listed but not
    entered) lstats every entry; an entry the walk cannot read is refused too (fail closed). A clone from
    rr/clone.py make_clone holds none of these."""
    dotgit = clone / ".git"
    try:
        st = os.lstat(dotgit)
    except OSError as e:
        raise S.SetupError(f"the warm clone {clone} has no .git folder ({e})") from e
    if not stat.S_ISDIR(st.st_mode):
        raise S.SetupError(f"the warm clone's {dotgit} is not a real folder (a symlink or a gitdir file): refused")
    if os.path.lexists(dotgit / "commondir"):
        raise S.SetupError(f"the warm clone's {dotgit} holds a commondir entry, which points git at another "
                           f"repository: refused")

    def _unreadable(e: OSError) -> None:
        raise S.SetupError(f"the warm clone's {dotgit} could not be walked ({e}): refused") from e

    for top, dirs, files in os.walk(dotgit, followlinks=False, onerror=_unreadable):
        for name in dirs + files:
            entry = os.path.join(top, name)
            if stat.S_ISLNK(os.lstat(entry).st_mode):
                raise S.SetupError(f"the warm clone's {dotgit} holds a symlink, {entry} -> {os.readlink(entry)}, "
                                   f"through which git would read or write outside the clone: refused")


def restore(template, clone, cargo_home, case_id: str, head: str) -> dict:
    """Copy a warm template's clone to `clone` and its CARGO_HOME to `cargo_home` (cp -Rpc), reset the clone's
    tracked files to HEAD, and return the template's status.json.

    Refused (SetupError) before anything is copied when `<template>/status.json` is missing or unreadable, or names
    another case or head; after the copy and before any git command, when the clone's .git is not a real folder or
    holds a commondir entry or a symlink (_check_git_dir); then when the reset, the index check or the `git status`
    check fails, when the index differs from HEAD (gitlinks included), or when tracked files in the work tree differ
    from the index (submodules ignored). FileExistsError when `clone` or `cargo_home` exists. `clone` and
    `cargo_home` may be relative; they are made absolute first. The run's HEAD check (run.py step 2) and leak check
    (step 3) still run on the restored clone, and step 5 checks the restored CARGO_HOME's git caches."""
    template = Path(template)
    # Absolute before use: _git passes -C clone and also --git-dir/--work-tree, which git resolves after the -C.
    clone = Path(os.path.abspath(clone))
    cargo_home = Path(os.path.abspath(cargo_home))
    try:
        status = json.loads((template / STATUS_FILE).read_text())
    except (OSError, ValueError) as e:
        raise S.SetupError(f"warm template {template}: no readable {STATUS_FILE} ({e})") from e
    if not isinstance(status, dict):
        raise S.SetupError(f"warm template {template}: {STATUS_FILE} is not an object")
    if status.get("case") != case_id or status.get("head") != head:
        raise S.SetupError(f"warm template {template} was saved for case {status.get('case')!r} at head "
                           f"{status.get('head')!r}, not {case_id!r} at {head!r}")
    clone.parent.mkdir(parents=True, exist_ok=True)
    _copy(template / CLONE_DIR, clone)
    _copy(template / CARGO_DIR, cargo_home)
    # Before any git command on the copy: refuse a .git that would point git at, or let it write into, another folder.
    _check_git_dir(clone)
    # From HEAD, not from the index (as `checkout -- .` would): the prerun's tests could leave changes staged, and a
    # checkout from the index would keep them.
    res = _git(clone, "checkout", "HEAD", "--", ".")
    if res.returncode != 0:
        raise S.SetupError(f"resetting the warm clone {clone} to HEAD failed: {res.stderr.strip()}")
    # Index against HEAD, gitlinks included: a path staged as new (in the index, not in HEAD), a gitlink among them,
    # survives `checkout HEAD -- .`. diff-index --cached compares the index with HEAD's tree only: it reads no work
    # tree file, so it runs no filter, and with gitlinks compared as commit ids it starts no process in a submodule
    # (measured, git 2.53: GIT_TRACE shows no child process; a new gitlink is listed). Fail closed on an error.
    # -z: each path ends in a NUL, unquoted, so any output at all is a difference; the output is never stripped,
    # since a path can be all whitespace (a gitlink named " " would otherwise strip to nothing and pass).
    idx = _git(clone, "diff-index", "--cached", "--name-only", "-z", "--ignore-submodules=none", "HEAD", "--")
    if idx.returncode != 0:
        raise S.SetupError(f"checking the warm clone {clone}'s index against HEAD failed: {idx.stderr.strip()}")
    if idx.stdout:
        names = [n for n in idx.stdout.split("\0") if n]
        raise S.SetupError(f"the warm clone {clone}'s index still differs from HEAD: {names!r}")
    # Work tree against the index: refuse when status fails (fail closed) or lists any tracked change.
    # --ignore-submodules=all: status otherwise enters each populated submodule (to report it dirty) and runs the
    # filters its own config (.git/modules/<name>/config) defines, which gitsafe's filter overrides do not cover.
    # Gitlinks are checked by diff-index above; a submodule's own files are not reset or checked.
    st = _git(clone, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=all")
    if st.returncode != 0:
        raise S.SetupError(f"git status on the warm clone {clone} failed: {st.stderr.strip()}")
    if st.stdout.strip():
        raise S.SetupError(f"the warm clone {clone} still differs from HEAD in tracked files: {st.stdout.strip()}")
    return status
