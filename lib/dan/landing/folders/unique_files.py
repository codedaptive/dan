import os
from collections.abc import Iterator
from pathlib import Path

from dan.landing.folders.differing_paths import LOCAL_DATA, differing_paths
from dan.landing.shared.cache import generated_cache
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import children


def unique_files(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> tuple[bool, list[str]]:
    """Whether the request has a tip to compare, and the paths in tree that its branch tip does not hold or, with no
    branch, that the closest of its dropped tips does not hold; with no tip, every path."""
    history, repo = ports.git_history, str(team.repo)
    request = f"{rec['zone']}/{rec['workspace']}"
    branch = f"refs/heads/req/{request}"
    tips = history.refs(repo, (branch,)).get(branch)
    tips = [tips] if tips else list(history.refs(repo, (f"refs/wuji/dropped/{request}/",)).values())
    files = dict(_contents(ports, tree, tree))
    if not tips:
        return False, differing_paths(files, {})
    return True, min((differing_paths(files, history.tree(repo, tip)) for tip in tips), key=len)


def _contents(ports: LandingPorts, tree: Path, folder: Path) -> Iterator[tuple[str, bytes]]:
    for entry in children(folder, ports=ports):
        if entry.name in LOCAL_DATA or (folder == tree and generated_cache(ports, entry)):
            continue
        path = entry.relative_to(tree).as_posix()
        if ports.files.is_link(entry):
            yield path, os.fsencode(ports.files.link_target(entry))
        elif ports.files.is_dir(entry):
            yield from _contents(ports, tree, entry)
        else:
            yield path, ports.files.read_bytes(entry)
