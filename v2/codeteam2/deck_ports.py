"""Bind deck readers without opening a mailbox for writing or starting a session."""
import os
from contextlib import closing, contextmanager
from functools import partial
from pathlib import Path

from dan.adapters.mailstore import SqliteMailStore
from dan.ports.deck import DeckPorts

from .program import clock, files, open_panes, open_team, proc, v1


@contextmanager
def repo_names(read_config):
    saved = v1.repo_name_of
    v1.repo_name_of = read_config
    try:
        yield
    finally:
        v1.repo_name_of = saved


def read_mail(path):
    return closing(SqliteMailStore(path, files=files, clock=clock, read_only=True))


def deck_ports():
    from dan.buildq.capacity import disk_free_gib
    return DeckPorts(files, clock, proc, os.environ, Path.home(), open_panes, read_mail,
                     v1.Team, open_team, repo_names, partial(disk_free_gib, proc=proc))
