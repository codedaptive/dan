import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from .estate_record_proof import estate_record_proof
from .open_paths_proof import open_paths_proof
from .serve_log_proof import serve_log_proof
from .stores_proof import stores_proof


def _read_only(pid: int) -> tuple[Path, ...]:
    try:
        result = subprocess.run(["ps", "-o", "comm=", "-p", str(pid)], capture_output=True, text=True)
    except (OSError, UnicodeError) as exc:
        pytest.fail(f"Cannot identify scratch moot executable: {exc}")
    if result.returncode:
        pytest.fail(f"ps exited {result.returncode} for scratch moot: {result.stderr}")
    command = Path(result.stdout.strip())
    if not command.is_absolute():
        pytest.fail(f"Expected an absolute scratch moot executable path, got {result.stdout!r}")
    executable = command.resolve()
    if not executable.is_file():
        pytest.fail(f"Scratch moot executable is not a file: {executable}")
    bundles = sorted(path for path in executable.parent.glob("*.bundle") if path.is_dir())
    return (executable, *bundles)


def _entries(output: str) -> list[tuple[str, str, str]]:
    opens = []
    fd = access = name = ""
    for line in output.splitlines():
        if line.startswith("f"):
            if name.startswith("/"):
                opens.append((fd, access, name))
            fd, access, name = line[1:], "", ""
        elif line.startswith("a"):
            access = line[1:]
        elif line.startswith("n"):
            name = line[1:]
    if name.startswith("/"):
        opens.append((fd, access, name))
    return opens


def _open_paths(pid: int, root: Path) -> None:
    roots = (
        root,
        Path("/System"),
        Path("/usr"),
        Path("/private/var/db"),
        Path("/dev"),
        Path("/Library/Apple"),
    )
    try:
        result = subprocess.run(
            ["lsof", "-n", "-P", "-p", str(pid), "-F", "fan"], capture_output=True, text=True,
        )
    except (OSError, UnicodeError) as exc:
        pytest.fail(f"Cannot inspect scratch moot with lsof: {exc}")
    if result.returncode:
        pytest.fail(f"lsof exited {result.returncode} for scratch moot: {result.stderr}")
    open_paths_proof(_entries(result.stdout), roots, _read_only(pid))


def scratch_proof(
    pid: int, root: Path, estate: Path, observer: Path, port: int, lines: list[str],
) -> Callable[[], None]:
    metadata = estate / "estate.json"
    if metadata.resolve() != metadata:
        pytest.fail(f"Unexpected scratch estate metadata path: {metadata.resolve()}")
    try:
        record = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        pytest.fail(f"Cannot read scratch estate metadata {metadata}: {exc}")
    estate_record_proof(record)
    serve_log_proof(estate, port, lines)
    _open_paths(pid, root)
    stores_proof(observer, lines[:], required=False)
    return lambda: stores_proof(observer, lines[:], required=True)
