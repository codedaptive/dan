"""Bind the ownership reader to the checkout's local files."""
from functools import partial

from dan.adapters.files import LocalFiles
from dan.hooks.zone_guard import ownership

_files = LocalFiles()
load_walls = partial(ownership.load_walls, read_text=_files.read_text, expand=_files.expanduser,
                     read_manifest=partial(_files.read_manifest, binary=True))
