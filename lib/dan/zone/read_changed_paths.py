from pathlib import Path

from dan.model.errors import GitError, ProcessError


def read_changed_paths(root: Path, *, ports) -> list[str] | None:
    try:
        if ports.request_changes is None:
            return None
        return ports.request_changes(root)
    except (GitError, OSError, ValueError, ProcessError):
        return None
