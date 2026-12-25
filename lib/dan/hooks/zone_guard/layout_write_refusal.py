import os
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.held_at_base import held_at_base
from dan.hooks.zone_guard.layout_refusal import layout_refusal
from dan.hooks.zone_guard.repo_layout import repo_layout
from dan.hooks.zone_guard.request_base import request_base
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_fault import WujiFault
from dan.hooks.zone_guard.wuji_kind import wuji_kind


def layout_write_refusal(ctx: Session, path: str, cwd: str | Path | None) -> str | None:
    if not path or (cwd is None and not os.path.isabs(ctx.expand(path))):
        return None
    target = resolve(ctx, path, cwd)
    if ctx.lexists(target):
        return None
    root = worktree_root(ctx, target)
    if root is None:
        return None
    rel = os.path.relpath(target, root)
    if rel in (".", "..") or rel.startswith("../"):
        return None
    record = wuji_kind(ctx, root)
    if isinstance(record, WujiFault):
        return record.refusal
    layout = repo_layout(ctx, root)
    if layout is None or held_at_base(ctx, root, request_base(ctx, root) or "HEAD", rel):
        return None
    return layout_refusal(ctx, layout, root, rel)
