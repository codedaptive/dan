"""Bind the ownership reader to the checkout's local files."""
from functools import partial

from dan.adapters.files import LocalFiles
from dan.hooks.zone_guard import ownership


def load_walls(*, files=None, **inputs):
    if files is None:
        files = LocalFiles()
    return ownership.load_walls(read_text=files.read_text, expand=files.expanduser,
                                read_manifest=partial(files.read_manifest, binary=True), **inputs)
