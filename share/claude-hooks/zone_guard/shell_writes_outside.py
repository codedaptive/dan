"""shell_writes_outside: which paths a shell call changed are outside the lane's walls as land's G1 counts them
(SPEC v5.5 §18.3), so shell_writes_check keeps what G1 would land and undoes the rest."""
from pathlib import Path

import zone_guard.config  # noqa: F401  (before lane_walls: it puts share/ on sys.path)
from lane_walls import refused_by                                # the ownership rule, shared with push-up and G1
from zone_guard.check_write import check_write
from zone_guard.denied import Denied
from zone_guard.generated_write import generated_write
from zone_guard.jin_receipts_kept import jin_receipts_kept
from zone_guard.lane_rule import lane_rule


def _walls_keep(root: Path, rel: str) -> bool:
    """Whether the walls keep rel: check_write lets a write to it through (in_area, a lock file, lane_shared, the
    lane's own reference doc, the §18 generated crossing), and G1 lands it too. check_write also lets through
    classify's "own" names at a worktree's top (.claude/, .ledger.md, cargo-target*, test records, an untracked
    top-level file), which G1 counts outside; those are judged as G1 does: kept only when refused_by lets the lane
    edit them or they cross as generated files. A generated file the manifest's orchestrator_owns names never
    crosses in G1 (crossing_files), though generated_write lets it through, so it is not kept."""
    p = str(root / rel)
    try:
        check_write(p, str(root), "shell write", literal=True)
    except Denied:
        return False
    walls = lane_rule()
    return refused_by(rel, walls) is None or (generated_write(p) and not walls.orchestrator_owned(rel))


def shell_writes_outside(root: Path, rels: list[str]) -> list[str]:
    """Of rels (repo-relative paths in worktree root), in order, those G1 would refuse: not kept by the walls and not
    a ccjin receipt or tests list G1's receipt rule lets cross (jin_receipts_kept)."""
    outside = [rel for rel in rels if not _walls_keep(root, rel)]
    receipts = jin_receipts_kept(root, outside)
    return [rel for rel in outside if rel not in receipts]
