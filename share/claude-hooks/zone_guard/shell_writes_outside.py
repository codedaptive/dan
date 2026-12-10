"""shell_writes_outside: which paths a shell call changed are outside the lane's walls as land's G1 counts them
(SPEC v5.5 §18.3), so shell_writes_check keeps what G1 would land and undoes the rest."""
from pathlib import Path

import zone_guard.config  # noqa: F401  (before lane_walls: it puts share/ on sys.path)
from lane_path_matches import path_matches                       # the walls' match rule, which land's touches_zone uses
from lane_walls import refused_by                                # the ownership rule, shared with push-up and G1
from zone_guard.generated_write import generated_write
from zone_guard.jin_receipts_kept import jin_receipts_kept
from zone_guard.lane_rule import lane_rule


def _in_g1_zone(rel: str, walls) -> bool:
    """Whether rel is in the lane's zone as land's Team._zones builds it and touches_zone matches it: a "." lane with
    owns has exactly its owns, a "." lane without owns the whole repo, any other lane its zone folder and its owns."""
    zone, owns = walls.zone.strip("/") or ".", [o.strip("/") for o in walls.owns]
    dirs = owns if zone == "." and owns else [zone, *owns]
    return any(d in (".", "") or path_matches(rel, d) for d in dirs)


def _walls_keep(root: Path, rel: str) -> bool:
    """Whether rel is kept: it is in the lane's G1 zone (_in_g1_zone), a lock file, a lane_shared path or the lane's
    own reference doc, and refused_by lets the lane edit it; or it is a §18 generated crossing (generated_write) the
    manifest's orchestrator_owns does not name. The guard stays stricter than land's G1 here on purpose: a path
    orchestrator_owns names inside the lane's zone, and a zone's reference doc outside the reference folders, are
    refused here though G1 keeps them (a boundary finding against land)."""
    walls = lane_rule()
    if ((_in_g1_zone(rel, walls) or walls.lockfile(rel) or walls.lane_shared_path(rel) or walls.owns_doc(rel))
            and refused_by(rel, walls) is None):
        return True
    return generated_write(str(root / rel)) and not walls.orchestrator_owned(rel)


def shell_writes_outside(root: Path, rels: list[str]) -> list[str]:
    """Of rels (repo-relative paths in worktree root), in order, those G1 would refuse: not kept by _walls_keep and not
    a ccjin receipt or tests list G1's receipt rule lets cross (jin_receipts_kept)."""
    outside = [rel for rel in rels if not _walls_keep(root, rel)]
    receipts = jin_receipts_kept(root, outside)
    return [rel for rel in outside if rel not in receipts]
