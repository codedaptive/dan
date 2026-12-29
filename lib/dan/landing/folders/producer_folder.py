from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.zones import ccwuji_folder_retry
from dan.landing.landing.workspace import prepare
from dan.landing.moves.change_lock import change_lock
from dan.landing.wo_trees.links import root_links
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def producer_folder(ports: LandingPorts, team: Team, zone: str, words: list[str]) -> Iterator[tuple[Path, str]]:
    """A request folder of its own for one ZIT of zone: the zone's tip merged with exactly the ZONE@COMMIT words,
    which ccwuji takes only at a folder request (SPEC v5.5 §17A step 3). Yields the folder and the zone tip it holds.
    The folder and its branch are dropped after the run, and a killed run's before the next. The zone's ZIT lock is
    held throughout."""
    folder = team.root / "zit" / zone
    paths = zone_folder_paths(ports, team, zone)
    for word in words:
        group, _, commit = word.partition("@")
        paths += zone_folder_paths(ports, team, group, at=commit)

    def add() -> str:
        with change_lock(ports, team, zone):
            ports.history.add_request_folder(team.repo, team.root / "zwt" / zone, folder, f"zit-{zone}",
                                             [f"zone/{zone}", *words], list(dict.fromkeys(paths)), wait=False)
            return ports.git_history.verified_commit(str(team.repo), f"refs/heads/zone/{zone}")

    with ports.history.zit_lock(team.repo, f"zone/{zone}"):
        _drop(ports, team, zone, folder)
        ports.files.ensure_folder(folder.parent)
        try:
            tip = ccwuji_folder_retry(ports, add, f"zit {zone}")
            root_links(ports, team, folder)
            prepare(ports, team, folder)
            yield folder, tip
        finally:
            _drop(ports, team, zone, folder)


def _drop(ports: LandingPorts, team: Team, zone: str, folder: Path) -> None:
    if ports.files.exists(folder):
        ports.history.wuji.remove(team.repo, folder, drop=True)
    repo, branch = str(team.repo), f"req/{zone}/zit-{zone}"
    if ports.git_history.verified_commit(repo, f"refs/heads/{branch}"):
        ports.git_history.delete_branch(repo, branch)
