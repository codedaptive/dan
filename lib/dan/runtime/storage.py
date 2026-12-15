"""Folder operations with the error policies used by session maintenance."""
from contextlib import contextmanager
from pathlib import Path

from dan.ports.files import Files


def discard(files: Files, path: Path):
    try:
        files.remove_tree(path)
    except OSError:
        pass


@contextmanager
def scratch_file(files: Files, name: str):
    directory = files.temporary_folder()
    try:
        yield str(Path(directory) / name)
    finally:
        files.discard_folder(directory)
