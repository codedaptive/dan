"""codeteam_stale_index_lock: remove a stale index.lock from a request folder's own git worktree gitdir, so a git call
killed part-way there does not refuse every later call in that folder."""

from pathlib import Path
import sys

_LSOF = "/usr/sbin/lsof"


def remove_stale_index_lock(folder, run) -> None:
    """When `folder` is a request folder (its `.git` file names a gitdir whose HEAD is on a `req/` branch) and that
    gitdir holds a 0-byte index.lock, ask `run(["/usr/sbin/lsof", <lock>], capture_output=True, text=True)` who holds
    it. Exit 1 with empty stderr: no holder, so the lock is removed and one stderr line names it. Exit 0: held, left
    alone, nothing printed. Anything else, or lsof not runnable: left alone, with one stderr line naming the lock and
    saying the check could not run. Any other folder, a non-empty lock, or a file that cannot be read: nothing."""
    lock = _request_lock(Path(folder))
    if lock is None:
        return
    try:
        result = run([_LSOF, str(lock)], capture_output=True, text=True)
    except OSError as error:
        print(f"left {lock}: could not check whether a process holds it ({error})", file=sys.stderr)
        return
    if result.returncode == 0:
        return
    if result.returncode == 1 and not result.stderr:
        lock.unlink(missing_ok=True)
        print(f"removed stale {lock}: 0 bytes and no process holds it", file=sys.stderr)
        return
    print(f"left {lock}: could not check whether a process holds it "
          f"(lsof exited {result.returncode}: {result.stderr.strip()})", file=sys.stderr)


def _request_lock(folder):
    # The 0-byte index.lock in folder's own worktree gitdir when folder is on a req/ branch, else None. The path keeps
    # the gitdir as `.git` writes it (joined to folder when relative), so the name printed is the one git reports.
    try:
        written = (folder / ".git").read_text()
        if not written.startswith("gitdir: "):
            return None
        gitdir = folder / written.removeprefix("gitdir: ").strip()
        if not (gitdir / "HEAD").read_text().startswith("ref: refs/heads/req/"):
            return None
        lock = gitdir / "index.lock"
        return lock if lock.is_file() and lock.stat().st_size == 0 else None
    except (OSError, UnicodeDecodeError):
        return None
