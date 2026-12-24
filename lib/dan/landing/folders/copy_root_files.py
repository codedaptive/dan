from pathlib import Path

from dan.landing.folders.roots import missing_root_files
from dan.ports.files import is_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


MAKEFILES = ("GNUmakefile", "makefile", "Makefile")


def copy_root_files(ports: LandingPorts, team: LandingTeam, folder: Path) -> None:
    paths = missing_root_files(ports, team, folder, skip=MAKEFILES)
    if set(MAKEFILES).isdisjoint(ports.files.list_folder(folder)):
        names = ports.files.list_folder(team.repo)
        for name in MAKEFILES:
            if name in names:
                paths.insert(0, name)
                break
    for path in paths:
        source = team.repo / path
        if is_file(ports.files, source):
            target = folder / path
            ports.files.ensure_folder(target.parent)
            ports.files.copy_metadata_and_bytes(source, target)
