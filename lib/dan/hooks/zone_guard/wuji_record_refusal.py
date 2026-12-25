from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_kind import wuji_kind


def wuji_record_refusal(ctx, path: str) -> str | None:
    """The refusal of a write to path, for every session, when the Wuji record of the worktree holding it is there but
    cannot be read (SPEC v5.5 §8); None otherwise, a folder with no record included."""
    root = worktree_root(ctx, path)
    record = wuji_kind(ctx, root) if root is not None else None
    return f"`{path}`: {record.refusal}" if isinstance(record, WujiFault) else None
