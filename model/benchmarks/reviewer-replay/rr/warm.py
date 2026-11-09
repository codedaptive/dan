"""Warm builds: a case's clone and CARGO_HOME saved after one pre-run of the zone's tests at head, and restored into
later runs of the same case (README.md "Warm builds", DESIGN.md "Library contract").

A cold run compiles the product inside its time cap. A warm template moves that cost out of the run: `run.py
--prerun-save DIR` sets a case up as usual, runs the zone's tests at head under the run's sandbox and environment
(zone_test_command; no model, no token), then moves the clone and CARGO_HOME into DIR (prerun_save). `run.py --warm
DIR` copies them back (restore) instead of cloning and copying the cargo caches: into a new staging folder in the run
base, outside the run root a surviving prerun process could write, where it checks the clone's .git, resets the
clone to HEAD and checks the result, then renames both trees into the run root.

The build output is reused only at the paths it was built at: cargo fingerprints a registry crate by the path of its
source (under CARGO_HOME) and SwiftPM ties a build to its folder (codeteam zone/zone.mk:16-17). So both modes use
stable_root, the fixed run root `<run base>/rr-<case id>`, and restore renames the trees to those same paths. The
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
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import gitsafe, ptyrefused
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
# Opens a folder relative to a descriptor (or the run base by its resolved path): O_NOFOLLOW refuses a symlink as the
# component opened, and O_DIRECTORY anything but a folder (the pattern of rr/results.py _DIR_FLAGS).
_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


@dataclass(frozen=True)
class RootId:
    """The identity of the run-root folder stable_root made: (st_dev, st_ino). restore refuses a run root whose
    folder is not this one, so a survivor that moved the root aside and made a new folder of the same name (its
    grant covers the run root's own name) is caught. Compared with == (dataclass equality)."""
    dev: int
    ino: int


def stable_root(run_base, case_id: str) -> tuple[Path, RootId]:
    """Create `<run_base>/rr-<case_id>`, the same path for every warm run of the case, so build output made there is
    valid when restored there; return it and its RootId, for restore. Refused (SetupError) inside model/benchmarks or
    ~/devlop before anything is made; FileExistsError while another run of the case holds the path (one run per case
    at a time).

    The folder is made with mkdir relative to a descriptor of the resolved run base and then opened relative to that
    same descriptor with O_NOFOLLOW, and the identity is the open folder's fstat, so a symlink at the name is refused
    and the identity is taken here, at creation, not later. One window stays: between the mkdir and the open, a
    process with a grant on the name could swap in its own real folder (macOS has no mkdir that returns a
    descriptor); a survivor of an earlier run of the case is the only such process."""
    root = Path(run_base) / f"rr-{case_id}"
    S.check_run_root(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    bfd = os.open(os.path.realpath(root.parent), _DIR_FLAGS)
    try:
        os.mkdir(root.name, dir_fd=bfd)
        fd = os.open(root.name, _DIR_FLAGS, dir_fd=bfd)
    finally:
        os.close(bfd)
    try:
        st = os.fstat(fd)
    finally:
        os.close(fd)
    return root, RootId(st.st_dev, st.st_ino)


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
    move the clone to `<dst>/clone` and `cargo_home` to `<dst>/cargo-home`, and write `<dst>/status.json`: status
    (pty-refused when the log has anchored evidence), cap_status (the capped process's status), returncode,
    elapsed_s, swift_rc and rust_rc from the log's last "prerun exit" line (None when it has none, as after a
    timeout), pty_refused (the evidence list), and `meta` (case, head, zone). Returns that dict. An OSError reading
    the log back fails closed: status is pty-unchecked, pty_refused and both test exit codes are None, and
    status.json is still written.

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
    # Mark rather than retry: the same profile denies the same terminal numbers, and both trees have already
    # moved into the template after its tests ran. A template folder is never written over.
    try:
        data = log.read_bytes()
    except OSError:
        run_status = ptyrefused.PTY_UNCHECKED
        evidence = None
        swift_rc, rust_rc = None, None
    else:
        # No model runs in a prerun: the entire log is the sandboxed tests' stdout and stderr, hence process evidence.
        evidence = ptyrefused.find_in_log(data)
        run_status = ptyrefused.outcome(res.status, evidence)
        found = _EXIT_LINE.findall(data)
        swift_rc, rust_rc = (int(found[-1][0]), int(found[-1][1])) if found else (None, None)
    status = {"status": run_status, "cap_status": res.status, "returncode": res.returncode,
              "elapsed_s": res.elapsed_s, "swift_rc": swift_rc, "rust_rc": rust_rc,
              "pty_refused": evidence, **meta}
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
    # (or any tree or blob) for another, so the reset and the checks use HEAD's own objects. `clone` is restore's
    # staged clone, an absolute path (the staging folder is made in the resolved run base): a relative
    # --git-dir/--work-tree would be resolved again inside -C's folder.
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


# The staging folder's name prefix. A prerun survivor's sandbox grants writes by whole path (subpath(RUN_ROOT),
# subpath(RUN_TMP), the per-user T/ and C/), so the name is not the boundary: the run base, which the survivor cannot
# write, and mkdtemp's new random name are. The prefix keeps staging folders out of the run folders' name families,
# `<run base>/rr-...` and `<run base>/rrt-...`.
STAGING_PREFIX = ".rr-restore-"


def _inside(path: str, top: str) -> bool:
    """`path` equals `top` or lies below it: a lexical test on absolute paths, by whole components; no symlink is
    resolved here (callers pass realpaths where resolution matters)."""
    top = top.rstrip(os.sep) or os.sep
    return path == top or path.startswith(top if top == os.sep else top + os.sep)


def _parts_under(dest: Path, run_root: Path, root_lex: str) -> list[str]:
    """The path components of `dest` below the run root; SetupError unless `dest` is strictly inside it.

    All lexical; the run root itself is never resolved (a survivor's grant covers its own name, so it can be swapped
    for a symlink, and a realpath would follow that). `dest` and `run_root` are absolute (abspath: `..` folded, no
    symlink followed). `dest` may be spelled under the run root as given (run.py's cargo_home is `root / cargo-home`)
    or under `root_lex`, the resolved run base joined with the run root's name (run.py's clone comes from
    S.contained, which resolves it, so with --run-base /tmp it starts /private/tmp). A clone S.contained resolved
    through a swapped root lies under neither and is refused. The components are walked from the pinned run-root
    descriptor with O_NOFOLLOW (_place), so this test only picks the components; it does not vouch for them on disk."""
    for top in (root_lex, str(run_root)):
        top = top.rstrip(os.sep) or os.sep
        if _inside(str(dest), top) and str(dest) != top:
            rel = str(dest)[len(top):].lstrip(os.sep)
            return rel.split(os.sep)
    raise S.SetupError(f"warm restore destination {dest} is not inside the run root {run_root} ({root_lex}): "
                       f"refused")


def _require_real_folder(path: Path, what: str) -> None:
    """SetupError unless `path` is a real folder by lstat (not a symlink, not a file, present)."""
    try:
        st = os.lstat(path)
    except OSError as e:
        raise S.SetupError(f"{what} {path} is missing ({e}): refused") from e
    if not stat.S_ISDIR(st.st_mode):
        raise S.SetupError(f"{what} {path} is not a real folder (a symlink or a file): refused")


def _open_root(base_real: str, name: str, run_root_id: RootId) -> int:
    """A descriptor of the run root: the resolved run base opened, then `name` opened relative to it with O_NOFOLLOW
    (a symlink at the run root's name fails with ELOOP or ENOTDIR and is refused), and its fstat compared with
    `run_root_id`, the folder stable_root made (a real folder made later under the same name, after the original was
    moved aside, is refused). The run base is resolved because no survivor can write it; the run root is not. The
    caller closes the descriptor. SetupError on any failure."""
    root = os.path.join(base_real, name)
    try:
        bfd = os.open(base_real, _DIR_FLAGS)
        try:
            fd = os.open(name, _DIR_FLAGS, dir_fd=bfd)
        finally:
            os.close(bfd)
    except OSError as e:
        raise S.SetupError(f"warm restore: the run root {root} could not be opened as a real folder ({e}): "
                           f"refused") from e
    st = os.fstat(fd)
    if RootId(st.st_dev, st.st_ino) != run_root_id:
        os.close(fd)
        raise S.SetupError(f"warm restore: the run root {root} is not the folder stable_root made (identity "
                           f"{st.st_dev}:{st.st_ino}, expected {run_root_id.dev}:{run_root_id.ino}): refused")
    return fd


def _place(src: Path, parts: list[str], root_fd: int, root_label: str) -> None:
    """Rename `src` (a folder in the staging folder) to `<run root>/<parts...>` without following any symlink on the
    way: from `root_fd` (the pinned run root, _open_root; not closed here), each folder below is opened relative to
    the one above it with O_NOFOLLOW, a missing one is made (mkdir with dir_fd, default mode), and the rename names
    its destination relative to the last descriptor. A symlink at any component below the run root fails the open
    (ELOOP or ENOTDIR) and is refused, not followed; the run root's own name was checked by _open_root. Not
    setup.safe_write: that checks by path, and the path can change between its check and its use. `src` itself must
    be a real folder by lstat (SetupError otherwise), so a link is never renamed into the run root.

    The rename refuses a destination that is a non-empty folder (ENOTEMPTY/EEXIST) or not a folder (ENOTDIR, a
    symlink included: rename does not follow it). An empty folder at the destination is replaced; that is harmless,
    since nothing in it is kept or read, and Python has no binding for macOS renamex_np(RENAME_EXCL), which would
    refuse it too. The staging folder sits in the run base, the run root's parent, so the rename stays on one
    filesystem and is atomic (EXDEV, a run root mounted from elsewhere, is refused). Any OSError becomes SetupError
    naming the destination."""
    dest = os.path.join(root_label, *parts)
    # restore checked both staged trees already; checked again here so _place never renames a link into the run root.
    _require_real_folder(src, "warm restore: the tree to move into place")
    fd = os.dup(root_fd)
    try:
        for name in parts[:-1]:
            try:
                os.mkdir(name, dir_fd=fd)
            except FileExistsError:
                pass
            nxt = os.open(name, _DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = nxt
        os.rename(src, parts[-1], dst_dir_fd=fd)
    except OSError as e:
        raise S.SetupError(f"warm restore: moving {src} into place at {dest} failed ({e}): refused (a symlink, a "
                           f"file or a non-empty folder on the way)") from e
    finally:
        os.close(fd)


def restore(template, clone, cargo_home, case_id: str, head: str, *, run_root, run_root_id: RootId,
            survivor_writable) -> dict:
    """Copy a warm template's clone and CARGO_HOME (cp -Rpc) into a new staging folder outside the run root, reset
    the staged clone's tracked files to HEAD and check it there, then rename both into place at `clone` and
    `cargo_home`; return the template's status.json.

    Why staging: a prerun process that outlived the prerun (setsid escapes run_capped's killpg) is still sandboxed,
    and its sandbox lets it write the run root (and the run temp folder and the per-user T/ and C/ folders). Checked
    and checked out inside the run root, the clone's .git could be swapped for a symlink between the check and the
    checkout. The staging folder is made new (mkdtemp: mode 0700, random name, prefix STAGING_PREFIX) in the run
    base, the run root's parent, which no survivor can write; every check and the checkout run there, and the trees
    reach the run root only by rename, at the same fixed paths the template was built at (cargo and SwiftPM reuse
    build output only there).

    The run root is never resolved: a survivor's grant covers its own name, so it could swap it for a symlink. Only
    the run base (its parent, which no survivor can write) is resolved; the run root is opened relative to it with
    O_NOFOLLOW and must be the folder stable_root made (`run_root_id`), and every rename is made relative to that
    one descriptor, held from before the copy to the last rename.

    `run_root` (keyword, required): the run root; `clone` and `cargo_home` must lie inside it (lexically, under its
    absolute spelling or under the resolved run base joined with its name). `run_root_id` (keyword, required): the
    RootId stable_root returned with it. `survivor_writable`
    (keyword, required, no default since it is a guard input): the folders besides the run root a sandboxed survivor
    can write that could contain the run base; run.py passes the per-user T/ and C/ (sandbox layer 7). RUN_TMP is not
    passed: it lies below the run base, so the base cannot be inside it. Restore refuses to stage inside any folder
    named. `clone`, `cargo_home` and `run_root` may be relative; they are made absolute first.

    Refused (SetupError) before anything is copied when `<template>/status.json` is missing or unreadable, or names
    another case or head, or has status pty-refused or pty-unchecked; when `clone` or `cargo_home` is not inside the
    run root; when the staging parent (the run base, resolved) equals or lies inside the run root or a
    `survivor_writable` folder; when the run root is a symlink, not a folder, or not the folder `run_root_id` names
    (_open_root). FileExistsError when `clone` or
    `cargo_home` exists. After the copy: when the staged clone or the staged cargo-home is not a real folder by lstat
    (cp copies a template symlink as the link). Then, all on the staged clone: when its .git is not a real folder or
    holds a commondir entry or a symlink (_check_git_dir, before any git command); when the reset, the index check or
    the `git status` check fails, when the index differs from HEAD (gitlinks included), when tracked files in the work
    tree differ from the index (submodules ignored), or when `rev-parse --verify HEAD` is not `head`. Then when
    either rename fails (_place: a symlink on the way, or something at the destination). On any failure the staging
    folder is removed; nothing at the run-root paths is removed. The run's HEAD check (run.py step 2) and leak check
    (step 3) run on the clone after it is in the run root, and step 5 checks the restored CARGO_HOME's git caches."""
    template = Path(template)
    clone = Path(os.path.abspath(clone))
    cargo_home = Path(os.path.abspath(cargo_home))
    run_root = Path(os.path.abspath(run_root))
    # Resolve the run base only; the run root's own name stays as given (see the docstring).
    base_real = os.path.realpath(run_root.parent)
    root_lex = os.path.join(base_real, run_root.name)
    try:
        status = json.loads((template / STATUS_FILE).read_text())
    except (OSError, ValueError) as e:
        raise S.SetupError(f"warm template {template}: no readable {STATUS_FILE} ({e})") from e
    if not isinstance(status, dict):
        raise S.SetupError(f"warm template {template}: {STATUS_FILE} is not an object")
    if status.get("case") != case_id or status.get("head") != head:
        raise S.SetupError(f"warm template {template} was saved for case {status.get('case')!r} at head "
                           f"{status.get('head')!r}, not {case_id!r} at {head!r}")
    if status.get("status") in (ptyrefused.PTY_REFUSED, ptyrefused.PTY_UNCHECKED):
        raise S.SetupError(f"warm template {template}: status {status['status']}, recorded pty_refused evidence "
                           f"{status.get('pty_refused')!r}; the template is not used. Re-run --prerun-save "
                           "with a fresh setup into a new folder.")
    clone_parts = _parts_under(clone, run_root, root_lex)
    cargo_parts = _parts_under(cargo_home, run_root, root_lex)
    # The staging parent is the run base: the same filesystem as the run root (so _place's rename is atomic) and
    # outside its subpath. Refused when it is inside anything a survivor can write, since then the survivor could
    # reach the staged clone between the check and the checkout, the race staging exists to close. The run root is
    # compared by its lexical path, never its realpath.
    for top in (root_lex, *(os.path.realpath(w) for w in survivor_writable)):
        if _inside(base_real, top):
            raise S.SetupError(f"warm restore: the staging parent {base_real} is inside {top}, which a surviving "
                               f"prerun process can write: refused")
    # Opened and identity-checked before anything is copied, and held to the last rename: a swap of the run root's
    # name after this point does not redirect the renames, which go to this folder wherever it is moved.
    root_fd = _open_root(base_real, run_root.name, run_root_id)
    try:
        for dest in (clone, cargo_home):
            if os.path.lexists(dest):
                raise FileExistsError(f"{dest} exists")
        try:
            stage = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX, dir=base_real))
        except OSError as e:
            raise S.SetupError(f"warm restore: making a staging folder in {base_real} failed ({e})") from e
        try:
            # Absolute (base_real is a realpath): _git passes -C and also --git-dir/--work-tree, which git resolves
            # after -C.
            sclone = stage / CLONE_DIR
            scargo = stage / CARGO_DIR
            _copy(template / CLONE_DIR, sclone)
            _copy(template / CARGO_DIR, scargo)
            # Before any git command: cp -R copies a symlink named on its command line as the link itself, so a
            # template whose clone or cargo-home is a symlink (a prerun can swap its clone folder for one before
            # prerun_save's rename) would leave a link in staging. The checks and the checkout would follow the link
            # and run on its target; the rename would move the link itself into the run root, pointing out of it.
            # Hence these lstat checks, and _place's check of its src. The staged copy is checked, not the template:
            # staging is out of a survivor's reach, the template is not ours to vouch for between a check and the copy.
            for staged in (sclone, scargo):
                _require_real_folder(staged, "the staged warm template copy")
            _reset_and_check(sclone, head)
            _place(sclone, clone_parts, root_fd, root_lex)
            _place(scargo, cargo_parts, root_fd, root_lex)
        finally:
            # Ours, in the run base, out of a survivor's reach: removed whole on failure, and empty (both trees
            # renamed out) on success. Never anything at the run-root paths: a tree already renamed there stays.
            shutil.rmtree(stage, ignore_errors=True)
    finally:
        os.close(root_fd)
    return status


def _reset_and_check(clone: Path, head: str) -> None:
    """restore's checks and checkout, run on the staged clone: _check_git_dir, `checkout HEAD -- .`, the index
    against HEAD, the work tree against the index, and HEAD itself against `head`. SetupError on any failure."""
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
    # HEAD itself, in staging: run.py step 2 reads HEAD again in the run root, where a survivor can write; this is
    # the HEAD check made where nothing else can.
    rp = _git(clone, "rev-parse", "--verify", "HEAD")
    if rp.returncode != 0 or rp.stdout.strip() != head:
        raise S.SetupError(f"the warm clone {clone}'s HEAD is {(rp.stdout.strip() or rp.stderr.strip())!r}, not "
                           f"{head!r}: refused")
