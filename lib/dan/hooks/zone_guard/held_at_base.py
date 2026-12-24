from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.log import log
from dan.model.errors import GitError


def held_at_base(ctx: Session, root: Path, base: str, rel: str) -> bool:
    try:
        return bool(ctx.ports.guarded.tree(str(root), base, paths=(rel,)))
    except GitError as error:
        log(ctx, "skip", f"Cannot check {rel} at {base}: {error!r}")
        return True
