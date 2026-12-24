"""zone-tool tingclean: remove this checkout's disposable Ting index once its writer has stopped."""
import sys
from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.model.process import Result
from dan.zone.check_idle_ting_store import check_idle_ting_store
from dan.zone.check_index_files import check_index_files
from dan.zone.check_quiesced import check_quiesced
from dan.zone.check_reopened import check_reopened
from dan.zone.check_ting_registered import check_ting_registered
from dan.zone.check_ting_schema import check_ting_schema
from dan.zone.check_unchanged import check_unchanged
from dan.zone.check_writer_record import UNREADABLE, check_writer_record

WAIT_SECONDS = 10
POLL_SECONDS = 0.2
IGNORE_HEADER = "# Ting data files"


def cmd_tingclean(args, *, ports) -> int:
    """Close Ting's handles on this checkout, then remove its index files and print the bytes reclaimed."""
    ccting = ports.env.get("CODETEAM_CCTING") or "ccting"
    try:
        root = Path(ports.git.root(str(ports.cwd)))
        index = root / ".ccting"
        if ports.files.is_link(index):
            return _fail(f"{index} is a symlink; nothing removed")
        snapshot = check_index_files(index, ports)
        if not snapshot:
            print(f"tingclean: 0 bytes reclaimed from {index}")
            return 0
        recorded = "writer.pid" in ports.files.list_folder(index)
        refusal = (_unproven(root, index, snapshot, recorded, ports) or _base_clone(root, ports)
                   or check_quiesced(root, ports) or (recorded and check_ting_schema(root, index, ports))
                   or check_ting_registered(root, ccting, ports) or _project_remove(root, ccting, ports))
    except GitError as error:
        return _fail(str(error).strip())
    if refusal:
        return _fail(refusal)
    refusal = ((recorded and _wait_for_writer(root, index, ports))
               or check_reopened(index, check_index_files(index, ports), ports)
               or check_unchanged(root, index, snapshot, ports))
    if refusal:
        return _fail(f"{refusal}; {root} is no longer registered with Ting: register it again with the kind and "
                     "base it had before trying again")
    unchanged = dict(check_index_files(index, ports).items() & snapshot.items())
    for path in unchanged:
        ports.files.remove(path)
    size = sum(size for _, size, _ in unchanged.values())
    print(f"tingclean: {size} bytes reclaimed from {index}")
    return 0


def _fail(message):
    print(f"tingclean: {message}", file=sys.stderr)
    return 1


def _unproven(root, index, files, recorded, ports):
    """Why the index is not shown to be Ting's for this root, or None."""
    if not _has_ting_ignore(index, ports):
        reason = ".gitignore is not Ting's"
    elif index / "ccting.db" not in files:
        reason = "ccting.db is not this root's own database"
    elif not recorded:
        return check_idle_ting_store(root, index, files, ports)
    else:
        reason = _writer_fault(root, index, files, ports)
    return reason and f"{index} is not proven Ting's index for {root} ({reason}); nothing removed"


def _writer_fault(root, index, files, ports):
    record = check_writer_record(index, ports) if index / "writer.pid" in files else UNREADABLE
    if record in (None, UNREADABLE):
        return "writer.pid cannot be read"
    if ports.files.resolve(record[1]) != ports.files.resolve(root):
        return f"writer.pid names {record[1]}"
    return None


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


def _project_remove(root, ccting, ports):
    """Why Ting could not forget the checkout, or None."""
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
    while record := check_writer_record(index, ports):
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
