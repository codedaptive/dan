import os
import re
from contextlib import ExitStack
from pathlib import Path

from dan.model.is_director import is_director
from dan.model.session_key import session_key


def _is_current_director(team, name: str, env) -> bool:
    manifest = env.get("CODETEAM_MANIFEST")
    if not manifest or Path(manifest).expanduser().resolve() != Path(team.manifest).resolve():
        return False
    if name != session_key(env) or not re.fullmatch(r"\w[\w.-]*", name) or not team.session(name):
        return False
    return any(is_director(row) and row.get("name") == name and not row.get("external")
               for row in team.data.manifest.get("assistants", []))


def _write_verified(directory: int, name: str, data: bytes) -> None:
    fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "w+b") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.seek(0)
            if stream.read() != data:
                raise OSError("Report verification failed")
    except OSError:
        os.unlink(name, dir_fd=directory)
        raise


def director_report(team, a, env, text: str) -> Path:
    """Save the current Director's report as a new file in its own ledger/reports and return the path."""
    if not _is_current_director(team, a.sender, env):
        raise SystemExit("Only the current team's Director can save a report")
    if (a.channel != "reports" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.md", a.to)
            or not text.strip()):
        raise SystemExit("Use reports, a new Markdown basename ending in .md and a nonempty report")
    parts = (team.data.root, "design", a.sender, "ledger", "reports")
    with ExitStack() as stack:
        directory = None
        for part in parts:
            directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            stack.callback(os.close, directory)
        _write_verified(directory, a.to, text.encode())
    return Path(*parts, a.to)
