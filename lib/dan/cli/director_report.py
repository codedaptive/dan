import os
import re
from contextlib import ExitStack
from pathlib import Path

from dan.runtime.is_director import is_director


def director_report(team, a, env, text) -> Path:
    name = a.sender
    manifest = env.get("CODETEAM_MANIFEST")
    if (not manifest or Path(manifest).resolve() != Path(team.manifest).resolve()
            or name != env.get("CODETEAM_SESSION") or not re.fullmatch(r"[\w.-]+", name)
            or name in (".", "..") or not team.session(name)
            or not any(is_director(row) and row.get("name") == name and not row.get("external")
                       for row in team.data.manifest.get("assistants", []))):
        raise SystemExit("Only the current team's Director can save a report")
    if (a.channel != "reports" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.md", a.to)
            or not text.strip()):
        raise SystemExit("Use reports, a new Markdown basename ending in .md and a nonempty report")
    root = team.data.root
    data = text.encode()
    with ExitStack() as stack:
        directory = None
        for depth, part in enumerate((root, "design", name, "ledger", "reports")):
            directory = _open_folder(part, directory, create=depth > 2)
            stack.callback(os.close, directory)
        fd = os.open(a.to, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "w+b") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
                stream.seek(0)
                if stream.read() != data:
                    raise OSError("Report verification failed")
        except OSError:
            os.unlink(a.to, dir_fd=directory)
            raise
    return root / "design" / name / "ledger" / "reports" / a.to


def _open_folder(part, directory, create):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        return os.open(part, flags, dir_fd=directory)
    except FileNotFoundError:
        if not create:
            raise
        os.mkdir(part, dir_fd=directory)
        return os.open(part, flags, dir_fd=directory)
