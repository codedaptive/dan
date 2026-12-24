from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.held_at_base import held_at_base
from dan.hooks.zone_guard.layout_refusal import layout_refusal
from dan.hooks.zone_guard.repo_layout import repo_layout


def shell_writes_unplaced(ctx: Session, root: Path, base: str, changed: list[str], excluded: set[str]) -> dict[str, str]:
    layout = repo_layout(ctx, root)
    if layout is None:
        return {}
    reasons = {}
    for rel in changed:
        if rel in excluded or not ctx.lexists(root / rel):
            continue
        if held_at_base(ctx, root, base, rel):
            continue
        if why := layout_refusal(ctx, layout, root, rel):
            reasons[rel] = why
    return reasons
