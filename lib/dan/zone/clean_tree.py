import sys
from collections.abc import Callable
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.model.dan_version import dan_version
from dan.model.errors import FileError, JjError
from dan.paths.build_output import BUILD_OUTPUT_DIRS
from dan.paths.fault_log import fault_log_path
from dan.paths.is_build_output import is_build_output
from dan.ports.files import Files
from dan.zone.ports import Ports
from dan.zone.read_zit_holder import read_zit_holder
from dan.zone.refused_text import refused_text
from dan.zone.wait_bound import wait_bound


def _refuse(reason: str) -> int:
    print(f"zone-clean: {refused_text(reason)}", file=sys.stderr)
    return 2


def _outputs(ports: Ports, root: str) -> tuple[list[Path], list[Path]]:
    files = ports.files
    remove = []
    keep = []
    for parent, dirs, _ in files.walk(root):
        descend = []
        for name in dirs:
            folder = Path(parent) / name
            if name == ".git" or files.is_link(folder):
                continue
            if name in BUILD_OUTPUT_DIRS:
                relative = folder.relative_to(root)
                if is_build_output(ports.git, root, relative.as_posix()):
                    remove.append(folder)
                    continue
                keep.append(relative)
            descend.append(name)
        dirs[:] = descend
    return remove, keep


def _clean(root: str, folder_bytes: Callable[[Files, list[Path]], dict[str, int]], ports: Ports) -> int:
    folders, kept = _outputs(ports, root)
    for relative in kept:
        print(f"zone-clean: kept {relative} (holds tracked files)")
    sizes = folder_bytes(ports.files, folders)
    total = 0
    exit_code = 0
    for folder in folders:
        size = sizes[str(folder)]
        try:
            ports.files.remove_tree(folder)
        except FileError as error:
            print(f"zone-clean: could not remove {folder.relative_to(root)}: {error}", file=sys.stderr)
            exit_code = 1
            continue
        total += size
        print(f"zone-clean: removed {folder.relative_to(root)} ({size} bytes)")
    print(f"zone-clean: freed {total} bytes")
    return exit_code


def _held_by(holder: tuple[int, str] | None) -> str:
    if holder is None:
        return "an unrecorded holder"
    pid, command = holder
    command = " ".join(command.splitlines())
    return f"pid {pid} ({command})" if command else f"pid {pid}"


def _clean_locked(root: str, folder_bytes: Callable[[Files, list[Path]], dict[str, int]], ports: Ports,
                  zone: str, path: Path, wait: bool) -> int:
    try:
        timeout = wait_bound(ports.env, files=ports.files) if wait else 0
        started = ports.clock.monotonic()
        token = ports.files.lock(path, timeout=timeout, mode=0o666)
    except FileError as error:
        return _refuse(f"could not take the ZIT lock of zone {zone}: {error}; nothing removed")
    if token is None:
        waited = ports.clock.monotonic() - started
        holder = read_zit_holder(ports.files, path)
        print(f"zone-clean: held by {_held_by(holder)}")
        if not wait:
            return 2
        try:
            append_fault(ports.files, ports.clock, fault_log_path(ports.home),
                         tool="zone-tool", version=dan_version(), reason="lock-wait",
                         folder=f"{path} pid {holder[0]}" if holder is not None else str(path),
                         minutes_lost=waited / 60, lock_bound=0)
        except OSError:
            print("zone-clean: lock-wait fault line could not be written", file=sys.stderr)
        return 2
    try:
        return _clean(root, folder_bytes, ports)
    finally:
        ports.files.unlock(token)


def clean_tree(root: str | None,
               folder_bytes: Callable[[Files, list[Path]], dict[str, int]], *, ports: Ports,
               wait: bool = True) -> int:
    if not root:
        return _refuse("zone root is empty")
    resolved = ports.files.resolve(root)
    if resolved == Path("/"):
        return _refuse("zone root is the filesystem root")
    if resolved != Path(root):
        return _refuse(f"{root} is not a resolved path")
    try:
        if ports.git.root(root) != str(resolved):
            return _refuse(f"{root} is not the top of a git worktree")
        if ports.git.root(str(ports.cwd)) != str(resolved):
            return _refuse(f"{root} is not the checkout zone-tool runs in ({ports.cwd})")
        held = ports.zit_lock(resolved) if ports.zit_lock else None
        if held is None:
            return _clean(root, folder_bytes, ports)
        return _clean_locked(root, folder_bytes, ports, *held, wait)
    except JjError as error:
        return _refuse(str(error))
