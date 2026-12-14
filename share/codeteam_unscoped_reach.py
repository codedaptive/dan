"""What a changed file in no zone's scope reaches (D486, Orc-Tessera #4362).

Reach (bin/codeteam-land) sends a changed file that no zone holds to every zone only when this module answers None. A
document reaches nothing of its own: a landing of documents alone runs no tests, so a document beside code must not
widen the run. A Cargo.lock reaches the zones holding the workspace crates it changes between the landing's base and
HEAD; tessera's one-line lock change otherwise ran 55 steps over 7 zones. Both sides of the lock are read with
`git show`, since the build may touch the working copy.
"""
import os
from functools import partial
from dan.zone.storage import is_file
from collections.abc import Callable
from pathlib import Path

from dan.zone.workspace import cargo_package_folders
from dan.testsel.cargo import lock_changed_folders


def unscoped_reach(tree, path: str, base: str | None, docs: tuple[str, ...],
                   owners: Callable[[str], set[str]], *, ports) -> set[str] | None:
    """The zones `path`, a changed file in no zone's scope, reaches: set() for a document (a `docs` suffix) and for any
    other file that is not a Cargo.lock (D615, Bob 2026-11-21: an integration run tests the changed kit and the kits
    that touch it, never every kit; a root file that a kit does depend on says so in [land.contracts], which the
    caller adds). For a Cargo.lock, the owners of the workspace folders whose packages it changes between `base` and
    HEAD. None, for the caller to answer every zone, only when a lock's reach is not known: no base, the lock missing
    at either side, no workspace manifest beside it, a lock that does not parse, or a reached folder no zone holds."""
    if path.endswith(docs):
        return set()
    if os.path.basename(path) != "Cargo.lock":
        return set()
    if base is None:
        return None
    sides = [ports.proc.run(["git", "show", f"{rev}:{path}"], cwd=str(tree), stdin=None)
             for rev in (base, "HEAD")]
    if any(side.returncode for side in sides):
        return None
    where = os.path.dirname(path)
    folders = cargo_package_folders(Path(tree) / where, walk=ports.files.walk,
                                    is_file=partial(is_file, ports=ports), read=ports.files.read_text)
    changed = None if folders is None else lock_changed_folders(sides[0].text(), sides[1].text(), folders)
    if changed is None:
        return None
    zones = [owners(f"{where}/{c}" if where else c) for c in changed]
    return None if not all(zones) else set().union(*zones)
