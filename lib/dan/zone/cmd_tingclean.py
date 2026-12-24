"""zone-tool tingclean: remove this checkout's disposable Ting index once its writer has stopped."""
import json
import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.zone.storage import children, is_dir

WAIT_SECONDS = 10
POLL_SECONDS = 0.2


def cmd_tingclean(args, *, ports) -> int:
    """Close Ting's handles on this checkout, then remove its index and print the bytes reclaimed."""
    root = Path(ports.git.root(str(ports.cwd)))
    index = root / ".ccting"
    writer = _live_writer(index, ports)
    foreign = writer is not None and ports.files.resolve(writer[1]) != ports.files.resolve(root)
    if foreign or not _disposable(index, ports):
        print(f"tingclean: 0 bytes reclaimed from {index}")
        return 0
    ccting = ports.env.get("CODETEAM_CCTING") or "ccting"
    try:
        result = ports.proc.run([ccting, "project", "remove", str(root)], env=ports.env)
    except ProcessError as error:
        result = Result(127, stderr=str(error).encode())
    if result.returncode:
        print(f"tingclean: {ccting} project remove {root} failed (exit {result.returncode}): "
              f"{result.error_text().strip()}", file=sys.stderr)
        return 1
    pid = _wait_for_writer(index, ports)
    if pid is not None:
        print(f"tingclean: Ting's writer (pid {pid}) for {root} is still running after {WAIT_SECONDS} s; "
              "nothing removed", file=sys.stderr)
        return 1
    print(f"tingclean: {_remove(_disposable(index, ports), ports)} bytes reclaimed from {index}")
    return 0


def _live_writer(index, ports):
    """The live writer's pid and root folder, or None."""
    try:
        record = json.loads(ports.files.read_text(index / "writer.pid"))
        pid, root = record["pid"], Path(record["root"])
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return (pid, root) if ports.proc.pid_alive(pid) else None


def _wait_for_writer(index, ports):
    """The pid still running at the deadline, or None once the writer has stopped."""
    deadline = ports.clock.monotonic() + WAIT_SECONDS
    while writer := _live_writer(index, ports):
        if ports.clock.monotonic() >= deadline:
            return writer[0]
        ports.clock.sleep(POLL_SECONDS)
    return None


def _disposable(index, ports):
    if not is_dir(index, ports=ports):
        return []
    return [path for path in children(index, ports=ports)
            if path.name == "writer.pid" or path.name.startswith(("ccting.db", "ccting-search"))]


def _remove(paths, ports):
    folders = {path for path in paths if ports.files.info(path, follow=False).is_dir}
    files = [file for path in paths for file in (ports.files.walk_files(path) if path in folders else [path])]
    size = sum(ports.files.info(file, follow=False).size for file in files)
    for path in paths:
        if path in folders:
            ports.files.remove_tree(path)
        else:
            ports.files.remove(path)
    return size
