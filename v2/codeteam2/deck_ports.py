"""Bind deck readers without opening a mailbox for writing or starting a session."""
import os
from contextlib import closing
from functools import partial
from pathlib import Path

from dan.adapters.mailstore import SqliteMailStore
from dan.ports.deck import DeckPorts

from dan.ports.git import RepositoryNames
from dan.program.session import open_session, runtime_ports
from dan.team.constants import CT_HOME
from .program import LoopManifest, clock, files, git, open_panes, open_team, proc


def deck_session(names: RepositoryNames):
    """Use a read-only name source for this deck, including pins and foreign lanes."""
    session = open_session(runtime_ports(checkout=CT_HOME), None)
    session.repo_name_of = names.checkout_name
    return session


def read_mail(path):
    return closing(SqliteMailStore(path, files=files, clock=clock, read_only=True))


def deck_ports():
    from dan.buildq.capacity import disk_free_gib
    reader = deck_session(git)

    class DeckManifest(LoopManifest):
        session = reader

    team = partial(open_team, session=reader, manifest_type=DeckManifest)
    return DeckPorts(files, clock, proc, os.environ, Path.home(), open_panes, read_mail,
                     reader.Team, team, partial(disk_free_gib, proc=proc))
