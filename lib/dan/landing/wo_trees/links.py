import errno
from pathlib import Path

from dan.model.errors import FileError
from dan.ports.landing import LandingPorts


def root_links(ports: LandingPorts, team, tree):
    """The manifest's [root_links] beside a tree: a request tree or a zone folder (fulcrum's FulcrumKit/Package.swift
    reads ../../moot-pin). A target's {root} and {home} are expanded as v1 expands them; a link that exists stays."""
    links = team.m.get("root_links") or {}
    if not links:
        return
    parent = Path(tree).parent
    ports.files.ensure_folder(parent)
    for name, target in links.items():
        try:
            ports.files.symlink(
                parent / name,
                ports.files.expanduser(
                    str(target).replace("{root}", str(team.root)).replace("{home}", str(team.root / "team"))
                ),
            )
        except FileError as error:
            if error.errno != errno.EEXIST:
                raise
            # Made before, or just now by another cut beside this tree: callers hold no folder lock here.
            pass
