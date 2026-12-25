from collections.abc import Iterator
from functools import partial
from pathlib import Path

from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.named_team_root import named_team_root
from dan.hooks.zone_guard.resolve import resolve


def _records_folders(ctx, root: Path) -> Iterator[Path]:
    folder = root / "team" / "hand-steps"
    resolvers = [ctx.resolved]
    if not root.is_absolute():
        resolvers.append(partial(resolve, ctx, cwd=ctx.cwd))
    for resolver in resolvers:
        try:
            records = Path(resolver(folder))
        except (OSError, ValueError, RuntimeError):
            continue
        if records.is_absolute():
            yield Path(str(records).casefold())


def hand_step_refusal(ctx, p: str, destructive: bool = False) -> str | None:
    if ctx.ORC_ZONE or not jin_team(ctx):
        return None
    root = named_team_root(ctx)
    if root is None:
        return None
    target = Path(p.casefold())
    if any(target.is_relative_to(records) or (destructive and records.is_relative_to(target))
           for records in _records_folders(ctx, root)):
        return f"`{p}` is a rule-2 hand-step record: only the orchestrator writes it; ask the orchestrator with a NOTE"
    return None
