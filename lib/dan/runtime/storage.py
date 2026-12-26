"""Folder operations used by session maintenance."""
from contextlib import contextmanager
from pathlib import Path

from dan.ports.files import Files


def discard(files: Files, path: Path) -> OSError | None:
    """Remove a folder; return the error when the removal fails."""
    try:
        files.remove_tree(path)
    except OSError as error:
        return error
    return None


@contextmanager
def scratch_file(files: Files, name: str):
    directory = files.temporary_folder()
    try:
        yield str(Path(directory) / name)
    finally:
        files.discard_folder(directory)
