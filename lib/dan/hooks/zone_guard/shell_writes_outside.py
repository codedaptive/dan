"""shell_writes_outside: which paths a shell call changed are outside the lane's walls as land's G1 counts them
(SPEC v5.5 §18.3), so shell_writes_check keeps what G1 would land and undoes the rest."""
from pathlib import Path

from dan.model.errors import GitError, JinError
from dan.jin.crossing import passing

from dan.paths.walls import refused_by                                # the ownership rule, shared with push-up and G1
from dan.hooks.zone_guard.generated_write import generated_write
from dan.hooks.zone_guard.lane_rule import lane_rule


def _walls_keep(ctx, root: Path, rel: str) -> bool:
    """Whether rel is kept: it is in the lane's G1 zone (lane_walls Walls.in_g1_zone), a lock file, a lane_shared path
    or the lane's own reference doc, and refused_by lets the lane edit it; or it is a §18 generated crossing
    (generated_write) the manifest's orchestrator_owns does not name. The guard stays stricter than land's G1 here on
    purpose: a path orchestrator_owns names inside the lane's zone, and a zone's reference doc outside the reference
    folders, are refused here though G1 keeps them (a boundary finding against land)."""
    walls = lane_rule(ctx)
    if ((walls.in_g1_zone(rel) or walls.lockfile(rel) or walls.lane_shared_path(rel) or walls.owns_doc(rel))
            and refused_by(rel, walls) is None):
        return True
    return generated_write(ctx, str(root / rel)) and not walls.orchestrator_owned(rel)


def shell_writes_outside(ctx, root: Path, rels: list[str]) -> list[str]:
    """Of rels (repo-relative paths in worktree root), in order, those G1 would refuse: not kept by _walls_keep and not
    a ccjin receipt or tests list G1's receipt rule lets cross (codeteam_jin_receipts_passing.jin_receipts_passing; a
    removed receipt or tests list crosses only when the commit at HEAD holds the folder's accepted receipt)."""
    outside = [rel for rel in rels if not _walls_keep(ctx, root, rel)]

    def status(folder):
        try:
            return ctx.ports.jin.status(folder) if ctx.ports.jin else {}
        except JinError:
            return {}

    def matches(parent, pattern):
        return [parent / name for name in ctx.ports.files.glob(pattern, root_dir=parent)
                if ctx.isfile(parent / name)]

    def head_blobs(tree, prefix):
        try:
            entries = ctx.ports.git.tree(str(tree), "HEAD", paths=(prefix,))
        except GitError:
            return ()
        return (path for path, entry in entries.items() if entry.kind == "blob")

    receipts = passing(root, outside, status=status, exists=ctx.ports.files.exists,
                       read_text=ctx.ports.files.read_text, matches=matches, head_blobs=head_blobs)
    return [rel for rel in outside if rel not in receipts]
