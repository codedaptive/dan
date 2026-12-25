from dan.hooks.zone_guard.ccwuji_verbs import WRITE_VERBS
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root
from dan.hooks.zone_guard.wuji_kind import wuji_kind


def ccwuji_actor_refused(ctx, verb: str, args: list[str], cwd: str | None) -> bool:
    """Whether the `ccwuji` command's words `args` name an actor (`--actor`, separate or joined by "=") on `verb`, a
    verb that writes (WRITE_VERBS). The one exception is `resolve` in a folder whose Wuji record is of kind zone; a
    folder that is unknown, has no record or has one that cannot be read (WujiFault) is refused."""
    if verb not in WRITE_VERBS or not any(a == "--actor" or a.startswith("--actor=") for a in args):
        return False
    if verb != "resolve" or cwd is None:
        return True
    root = worktree_root(ctx, resolve(ctx, cwd, cwd))
    record = wuji_kind(ctx, root) if root is not None else None
    return not isinstance(record, tuple) or record[0] != "zone"
