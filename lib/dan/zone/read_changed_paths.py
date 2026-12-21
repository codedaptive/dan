from pathlib import Path


def read_changed_paths(root: Path, *, ports) -> list[str] | None:
    """Return only changes the zone guard can attribute to this request."""
    try:
        if ports.request_changes is None:
            return None
        return ports.request_changes(root)
    except Exception:
        return None
