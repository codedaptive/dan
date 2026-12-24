"""zone-tool tingclean: remove this checkout's disposable Ting index once its writer has stopped."""
import errno
import json
import sys
from fnmatch import fnmatchcase
from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.model.process import Result
from dan.zone.storage import children, is_dir

WAIT_SECONDS = 10
POLL_SECONDS = 0.2
DISPOSABLE = ("ccting.db", "ccting.db-shm", "ccting.db-wal",
              "ccting-search*.db", "ccting-search*.db-shm", "ccting-search*.db-wal", "writer.pid")
UNREADABLE = (None, None)


def cmd_tingclean(args, *, ports) -> int:
    """Close Ting's handles on this checkout, then remove its index files and print the bytes reclaimed."""
    try:
        root = Path(ports.git.root(str(ports.cwd)))
        index = root / ".ccting"
        if ports.files.is_link(index):
            return _fail(f"{index} is a symlink; nothing removed")
        if _foreign_writer(root, index, ports) or not _disposable(index, ports):
            print(f"tingclean: 0 bytes reclaimed from {index}")
            return 0
        refusal = _base_clone(root, ports)
    except GitError as error:
        return _fail(str(error).strip())
    if refusal:
        return _fail(refusal)
    failure = _project_remove(root, ports) or _wait_for_writer(root, index, ports)
    if failure:
        return _fail(failure)
    files = _disposable(index, ports)
    size = sum(ports.files.info(path, follow=False).size for path in files)
    for path in files:
        ports.files.remove(path)
    print(f"tingclean: {size} bytes reclaimed from {index}")
    return 0


def _fail(message):
    print(f"tingclean: {message}", file=sys.stderr)
    return 1


def _base_clone(root, ports):
    """Why a main checkout's index must stay while worktrees overlay it, or None."""
    count = len(ports.git.worktrees(str(root)))
    own, common = (ports.files.resolve(root / ports.git.git_dir(str(root), common=shared)) for shared in (False, True))
    if count > 1 and own == common:
        return (f"{root} is the main checkout of {count} worktrees; its index is their overlays' base; "
                "nothing removed")
    return None


def _live_writer(index, ports):
    """The writer's pid and root folder, UNREADABLE for a record that cannot be trusted, None once it is gone."""
    try:
        record = json.loads(ports.files.read_text(index / "writer.pid"))
        pid, root = record["pid"], Path(record["root"])
    except OSError as error:
        return None if error.errno == errno.ENOENT else UNREADABLE
    except (ValueError, TypeError, KeyError):
        return UNREADABLE
    if type(pid) is not int:
        return UNREADABLE
    return (pid, root) if ports.proc.pid_alive(pid) else None


def _foreign_writer(root, index, ports):
    writer = _live_writer(index, ports)
    return writer not in (None, UNREADABLE) and ports.files.resolve(writer[1]) != ports.files.resolve(root)


def _project_remove(root, ports):
    """Why Ting could not forget the checkout, or None."""
    ccting = ports.env.get("CODETEAM_CCTING") or "ccting"
    try:
        result = ports.proc.run([ccting, "project", "remove", str(root)], env=ports.env)
    except ProcessError as error:
        result = Result(127, stderr=str(error).encode())
    if result.returncode:
        return f"{ccting} project remove {root} failed (exit {result.returncode}): {result.error_text().strip()}"
    return None


def _wait_for_writer(root, index, ports):
    """Why the writer still counts as live at the deadline, or None once it has stopped."""
    deadline = ports.clock.monotonic() + WAIT_SECONDS
    while writer := _live_writer(index, ports):
        if ports.clock.monotonic() >= deadline:
            if writer == UNREADABLE:
                return f"{index / 'writer.pid'} cannot be read after {WAIT_SECONDS} s; nothing removed"
            return (f"Ting's writer (pid {writer[0]}) for {root} is still running after {WAIT_SECONDS} s; "
                    "nothing removed")
        ports.clock.sleep(POLL_SECONDS)
    return None


def _disposable(index, ports):
    if not is_dir(index, ports=ports):
        return []
    return [path for path in children(index, ports=ports)
            if any(fnmatchcase(path.name, pattern) for pattern in DISPOSABLE)
            and ports.files.info(path, follow=False).is_file]
