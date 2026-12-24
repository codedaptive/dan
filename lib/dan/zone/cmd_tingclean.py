"""zone-tool tingclean: remove this checkout's disposable Ting index once its writer has stopped."""
import errno
import json
import sys
from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.model.process import Result
from dan.zone.check_idle_ting_store import check_idle_ting_store
from dan.zone.storage import children, is_dir

WAIT_SECONDS = 10
POLL_SECONDS = 0.2
DISPOSABLE = ("ccting.db", "ccting.db-shm", "ccting.db-wal", "writer.pid")
IGNORE_HEADER = "# Ting data files"
UNREADABLE = (None, None)


def cmd_tingclean(args, *, ports) -> int:
    """Close Ting's handles on this checkout, then remove its index files and print the bytes reclaimed."""
    try:
        root = Path(ports.git.root(str(ports.cwd)))
        index = root / ".ccting"
        if ports.files.is_link(index):
            return _fail(f"{index} is a symlink; nothing removed")
        files = _disposable(index, ports)
        if not files:
            print(f"tingclean: 0 bytes reclaimed from {index}")
            return 0
        recorded = "writer.pid" in ports.files.list_folder(index)
        refusal = _unproven(root, index, recorded, ports) or _base_clone(root, ports)
    except GitError as error:
        return _fail(str(error).strip())
    if not refusal and recorded:
        refusal = _project_remove(root, ports) or _wait_for_writer(root, index, ports)
        files = _disposable(index, ports)
    elif not refusal:
        refusal = check_idle_ting_store(root, index, files, ports) or _project_remove(root, ports)
    if refusal:
        return _fail(refusal)
    size = sum(ports.files.info(path, follow=False).size for path in files)
    for path in files:
        ports.files.remove(path)
    print(f"tingclean: {size} bytes reclaimed from {index}")
    return 0


def _fail(message):
    print(f"tingclean: {message}", file=sys.stderr)
    return 1


def _unproven(root, index, recorded, ports):
    """Why Ting's .gitignore, or a recorded writer.pid, does not show the index to be this root's, or None."""
    record = _writer_record(index, ports) if _is_regular(index / "writer.pid", ports) else None
    if not _has_ting_ignore(index, ports):
        reason = ".gitignore is not Ting's"
    elif not recorded:
        return None
    elif record in (None, UNREADABLE):
        reason = "writer.pid cannot be read"
    elif ports.files.resolve(record[1]) != ports.files.resolve(root):
        reason = f"writer.pid names {record[1]}"
    else:
        return None
    return f"{index} is not proven Ting's index for {root} ({reason}); nothing removed"


def _has_ting_ignore(index, ports):
    path = index / ".gitignore"
    if not _is_regular(path, ports):
        return False
    try:
        lines = ports.files.read_text(path).splitlines()
    except (OSError, ValueError):
        return False
    return "*" in lines and lines[0].startswith(IGNORE_HEADER)


def _base_clone(root, ports):
    """Why a main checkout's index must stay while worktrees overlay it, or None."""
    count = len(ports.git.worktrees(str(root)))
    own, common = (ports.files.resolve(root / ports.git.git_dir(str(root), common=shared)) for shared in (False, True))
    if count > 1 and own == common:
        return (f"{root} is the main checkout of {count} worktrees; its index is their overlays' base; "
                "nothing removed")
    return None


def _writer_record(index, ports):
    """The recorded pid and root folder, UNREADABLE for a record that cannot be trusted, None with no record."""
    try:
        record = json.loads(ports.files.read_text(index / "writer.pid"))
        pid, root = record["pid"], Path(record["root"])
    except OSError as error:
        return None if error.errno == errno.ENOENT else UNREADABLE
    except (ValueError, TypeError, KeyError):
        return UNREADABLE
    return (pid, root) if type(pid) is int else UNREADABLE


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
    while record := _writer_record(index, ports):
        if record != UNREADABLE and not ports.proc.pid_alive(record[0]):
            return None
        if ports.clock.monotonic() >= deadline:
            if record == UNREADABLE:
                return f"{index / 'writer.pid'} cannot be read after {WAIT_SECONDS} s; nothing removed"
            return (f"Ting's writer (pid {record[0]}) for {root} is still running after {WAIT_SECONDS} s; "
                    "nothing removed")
        ports.clock.sleep(POLL_SECONDS)
    return None


def _is_regular(path, ports):
    try:
        return ports.files.info(path, follow=False).is_file
    except OSError:
        return False


def _disposable(index, ports):
    if not is_dir(index, ports=ports):
        return []
    return [path for path in children(index, ports=ports) if path.name in DISPOSABLE and _is_regular(path, ports)]
