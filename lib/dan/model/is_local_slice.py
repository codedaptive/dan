"""Whether a slice of free text is shown as a local path: led by "/" or ".", and local by git's rule."""
from dan.model.is_local_path import is_local_path


def is_local_slice(piece: str) -> bool:
    return piece.startswith(("/", ".")) and is_local_path(piece)
