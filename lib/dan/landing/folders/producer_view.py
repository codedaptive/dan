from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from dan.landing.checks.detached_tree import detached_tree
from dan.landing.folders.cut import clone_build_output
from dan.landing.landing.workspace import prepare
from dan.landing.shared.commands import GATE, die, git, out
from dan.landing.wo_trees.links import root_links
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


@contextmanager
def producer_view(
    ports: LandingPorts, team: Team, folder: Path, zone: str, tip: str, sides: dict[str, str]
) -> Iterator[Path]:
    """The folder a run of the zone tests: folder itself with no producer side, else a detached tree of tip merged
    with each side, removed on exit. A side that does not merge fails the run."""
    if not sides:
        yield folder
        return
    commit = tip
    for producer, side in sorted(sides.items()):
        commit = _merged(ports, team, zone, commit, producer, side)
    with detached_tree(ports, team, commit, prefix="dan-zit-",
                       cleanup_failed=lambda path, error: ports.error(f"zit {zone}: {path} not removed: {error}")
                       ) as tree:
        clone_build_output(ports, folder, tree)
        root_links(ports, team, tree)
        prepare(ports, team, tree)
        yield tree


def _merged(ports: LandingPorts, team: Team, zone: str, commit: str, producer: str, side: str) -> str:
    merged = git(ports, team.repo, "merge-tree", "--write-tree", commit, side, check=False)
    if merged.returncode:
        die(ports, f"zit {zone}: FAIL: producer zone/{producer} does not merge: {merged.stdout.strip()}", GATE)
    return out(ports, team.repo, "commit-tree", merged.stdout.splitlines()[0], "-p", commit, "-p", side,
               "-m", f"zit {zone} with zone/{producer}")
