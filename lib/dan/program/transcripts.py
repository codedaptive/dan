"""Bind the session script's transcript reads to the local file system."""
from functools import partial

from dan.adapters.files import LocalFiles
from dan.team.read_tail import read_tail as read_lines

read_tail = partial(read_lines, LocalFiles())
