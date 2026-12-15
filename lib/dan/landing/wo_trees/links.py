import errno
from pathlib import Path

from dan.landing.shared.commands import WARM_DIRS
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


# After a clone succeeds, the unchanged sources in dest take src's mtimes (source_mtimes): a fresh checkout stamps every
# source newer than the cloned build output, and cargo then rebuilds every crate (moot slow#31 cause 2).


def warm_clone(ports: LandingPorts, src, dest):
    cloned = False
    for d in WARM_DIRS:
        s = Path(src) / d
        if ports.files.is_dir(s) and not ports.files.exists(Path(dest) / d):
            cp = ports.proc.run(["cp", "-c", "-R", str(s), str(Path(dest) / d)], stdin=None)
            cloned |= cp.returncode == 0
    if cloned:
        ports.source_mtimes(src, dest)
